import numpy as np
import pandas as pd
from typing import Dict, Any, List, Tuple
from .rsi import add_full_rsi_metrics

class RSIBacktester:
    def __init__(self, initial_capital: float = 1_000_000, fee_rate: float = 0.0005):
        self.initial_capital = initial_capital
        self.fee_rate = fee_rate

    def run_backtest(
        self,
        df: pd.DataFrame,
        rsi_period: int = 14,
        method: str = "wilder",
        buy_threshold: float = 30.0,
        sell_threshold: float = 70.0,
        strategy_type: str = "oversold_overbought", # "oversold_overbought", "divergence", "rsi_cross"
        use_trend_filter: bool = False,
        ma_filter_period: int = 200
    ) -> Dict[str, Any]:
        """
        RSIストラテジーのバックテストを実行する
        """
        if df.empty or len(df) < max(rsi_period, ma_filter_period if use_trend_filter else 0) + 10:
            return self._empty_result()
            
        data = add_full_rsi_metrics(df, period=rsi_period, method=method)
        
        if use_trend_filter:
            data['Trend_MA'] = data['Close'].rolling(window=ma_filter_period).mean()
        else:
            data['Trend_MA'] = np.nan

        # シグナル判定
        data['Signal'] = 0  # 1: Buy, -1: Sell, 0: Hold
        
        for i in range(1, len(data)):
            curr_rsi = data['RSI'].iloc[i]
            prev_rsi = data['RSI'].iloc[i-1]
            close = data['Close'].iloc[i]
            ma = data['Trend_MA'].iloc[i]
            
            # トレンドフィルター判定（使用する場合、価格がMAより上で買い許可）
            trend_ok_buy = (close > ma) if (use_trend_filter and not np.isnan(ma)) else True
            trend_ok_sell = (close < ma) if (use_trend_filter and not np.isnan(ma)) else True
            
            if strategy_type == "oversold_overbought":
                # 30以下から上抜けた時に買い、70以上から下抜けた時に売り
                if prev_rsi <= buy_threshold and curr_rsi > buy_threshold and trend_ok_buy:
                    data.iloc[i, data.columns.get_loc('Signal')] = 1
                elif prev_rsi >= sell_threshold and curr_rsi < sell_threshold and trend_ok_sell:
                    data.iloc[i, data.columns.get_loc('Signal')] = -1
                    
            elif strategy_type == "divergence":
                if data['Bullish_Divergence'].iloc[i] and trend_ok_buy:
                    data.iloc[i, data.columns.get_loc('Signal')] = 1
                elif data['Bearish_Divergence'].iloc[i] and trend_ok_sell:
                    data.iloc[i, data.columns.get_loc('Signal')] = -1
                    
            elif strategy_type == "rsi_cross":
                curr_sig = data['RSI_Signal'].iloc[i]
                prev_sig = data['RSI_Signal'].iloc[i-1]
                if prev_rsi <= prev_sig and curr_rsi > curr_sig and trend_ok_buy:
                    data.iloc[i, data.columns.get_loc('Signal')] = 1
                elif prev_rsi >= prev_sig and curr_rsi < curr_sig and trend_ok_sell:
                    data.iloc[i, data.columns.get_loc('Signal')] = -1

        # トレードシミュレーション
        capital = self.initial_capital
        position = 0  # 保有株数
        entry_price = 0.0
        equity_curve = []
        trades = []
        
        for i in range(len(data)):
            price = data['Close'].iloc[i]
            sig = data['Signal'].iloc[i]
            date = data.index[i]
            
            # シグナルに応じた全額売買
            if sig == 1 and position == 0:
                # 全額買いポジション構築
                position = int((capital * (1 - self.fee_rate)) // price)
                if position > 0:
                    entry_price = price
                    capital -= position * price * (1 + self.fee_rate)
                    trades.append({
                        'type': 'BUY', 'date': date, 'price': price, 'shares': position, 'capital': capital
                    })
                    
            elif sig == -1 and position > 0:
                # ポジション決済
                proceeds = position * price * (1 - self.fee_rate)
                pnl = proceeds - (position * entry_price)
                pnl_pct = (price - entry_price) / entry_price * 100
                capital += proceeds
                trades.append({
                    'type': 'SELL', 'date': date, 'price': price, 'shares': position,
                    'pnl': pnl, 'pnl_pct': pnl_pct, 'capital': capital
                })
                position = 0
                entry_price = 0.0
                
            # 総資産の評価
            current_equity = capital + (position * price)
            equity_curve.append(current_equity)

        data['Equity'] = equity_curve
        
        # 指標の計算
        metrics = self._calculate_metrics(data['Equity'], trades, self.initial_capital)
        metrics['df'] = data
        metrics['trades'] = trades
        return metrics

    def grid_search_parameters(
        self,
        df: pd.DataFrame,
        rsi_periods: List[int] = [7, 9, 14, 21, 28],
        buy_thresholds: List[float] = [20, 25, 30, 35],
        sell_thresholds: List[float] = [65, 70, 75, 80],
        strategy_type: str = "oversold_overbought"
    ) -> pd.DataFrame:
        """
        パラメータ感度分析（グリッドサーチ）を実行
        """
        results = []
        for period in rsi_periods:
            for buy_t in buy_thresholds:
                for sell_t in sell_thresholds:
                    if buy_t >= sell_t:
                        continue
                    res = self.run_backtest(
                        df, rsi_period=period, buy_threshold=buy_t, sell_threshold=sell_t, strategy_type=strategy_type
                    )
                    results.append({
                        'RSI_Period': period,
                        'Buy_Threshold': buy_t,
                        'Sell_Threshold': sell_t,
                        'Total_Return_%': res['total_return_pct'],
                        'Win_Rate_%': res['win_rate_pct'],
                        'Profit_Factor': res['profit_factor'],
                        'Max_Drawdown_%': res['max_drawdown_pct'],
                        'Total_Trades': res['total_trades']
                    })
        return pd.DataFrame(results)

    def _calculate_metrics(self, equity_series: pd.Series, trades: List[Dict], initial_capital: float) -> Dict[str, Any]:
        final_capital = equity_series.iloc[-1] if not equity_series.empty else initial_capital
        total_return_pct = (final_capital - initial_capital) / initial_capital * 100
        
        # ドローダウン
        cummax = equity_series.cummax()
        drawdown = (equity_series - cummax) / cummax * 100
        max_drawdown_pct = drawdown.min() if not drawdown.empty else 0.0
        
        # 決済トレードの分析
        sell_trades = [t for t in trades if t['type'] == 'SELL']
        total_trades = len(sell_trades)
        
        if total_trades > 0:
            winning_trades = [t for t in sell_trades if t['pnl'] > 0]
            losing_trades = [t for t in sell_trades if t['pnl'] < 0]
            win_rate_pct = len(winning_trades) / total_trades * 100
            
            gross_profit = sum([t['pnl'] for t in winning_trades])
            gross_loss = abs(sum([t['pnl'] for t in losing_trades]))
            
            profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)
        else:
            win_rate_pct = 0.0
            profit_factor = 0.0
            
        return {
            'final_capital': final_capital,
            'total_return_pct': round(total_return_pct, 2),
            'max_drawdown_pct': round(max_drawdown_pct, 2),
            'win_rate_pct': round(win_rate_pct, 2),
            'profit_factor': round(profit_factor, 2),
            'total_trades': total_trades
        }

    def _empty_result(self) -> Dict[str, Any]:
        return {
            'final_capital': self.initial_capital,
            'total_return_pct': 0.0,
            'max_drawdown_pct': 0.0,
            'win_rate_pct': 0.0,
            'profit_factor': 0.0,
            'total_trades': 0,
            'df': pd.DataFrame(),
            'trades': []
        }
