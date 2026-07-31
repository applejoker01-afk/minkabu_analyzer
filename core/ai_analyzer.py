import os
import pandas as pd
import requests
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv

load_dotenv()

# Gemini SDK (google-genai または google-generativeai) のロード
GEMINI_AVAILABLE = False
GENAI_SDK_TYPE = None

try:
    from google import genai
    GEMINI_AVAILABLE = True
    GENAI_SDK_TYPE = "google.genai"
except ImportError:
    try:
        import google.generativeai as genai_old
        GEMINI_AVAILABLE = True
        GENAI_SDK_TYPE = "google.generativeai"
    except ImportError:
        GEMINI_AVAILABLE = False

# Anthropic SDK のロード
CLAUDE_AVAILABLE = False
try:
    from anthropic import Anthropic
    CLAUDE_AVAILABLE = True
except ImportError:
    CLAUDE_AVAILABLE = False

class MultiAIAnalyzer:
    def __init__(
        self,
        gemini_api_key: Optional[str] = None,
        anthropic_api_key: Optional[str] = None,
        lmstudio_base_url: Optional[str] = None,
    ):
        self.gemini_api_key = gemini_api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self.anthropic_api_key = anthropic_api_key or os.environ.get("ANTHROPIC_API_KEY")
        # LM StudioのDeveloperタブで「Start Server」した際のデフォルトURL。
        # LM StudioはOpenAI互換のREST API(/v1/models, /v1/chat/completions)を提供するため、
        # openaiクライアントを使わずrequestsで直接叩く(依存を増やさないため)。
        self.lmstudio_base_url = (
            lmstudio_base_url or os.environ.get("LMSTUDIO_BASE_URL") or "http://localhost:1234/v1"
        ).rstrip("/")

    def fetch_available_gemini_models(self) -> List[str]:
        """
        Google APIに問い合わせて、現在アカウントで利用可能なすべてのGeminiモデルIDをリアルタイム取得します。
        """
        if not self.gemini_api_key:
            return []
        
        models = []
        try:
            if GENAI_SDK_TYPE == "google.genai":
                client = genai.Client(api_key=self.gemini_api_key)
                for m in client.models.list():
                    name = getattr(m, 'name', str(m))
                    if name.startswith("models/"):
                        name = name[7:]
                    if "gemini" in name.lower():
                        models.append(name)
            elif GENAI_SDK_TYPE == "google.generativeai":
                genai_old.configure(api_key=self.gemini_api_key)
                for m in genai_old.list_models():
                    if hasattr(m, 'supported_generation_methods') and 'generateContent' in m.supported_generation_methods:
                        name = m.name.replace("models/", "")
                        if "gemini" in name.lower():
                            models.append(name)
        except Exception as e:
            print(f"Failed to fetch live Gemini models: {e}")
            
        return sorted(list(set(models)), reverse=True)

    def fetch_available_lmstudio_models(self) -> List[str]:
        """
        LM Studioのローカルサーバー(OpenAI互換API)に問い合わせて、
        現在読み込まれているモデルのID一覧を取得する。
        事前にLM Studioアプリの「Developer」タブでローカルサーバーを起動し、
        モデルをロードしておく必要がある。サーバー未起動時は空リストを返す。
        """
        try:
            resp = requests.get(f"{self.lmstudio_base_url}/models", timeout=3)
            resp.raise_for_status()
            data = resp.json()
            return [m["id"] for m in data.get("data", [])]
        except Exception as e:
            print(f"Failed to fetch LM Studio models: {e}")
            return []

    def generate_analysis(
        self,
        stock_name: str,
        code: str,
        metrics: Dict[str, Any],
        model_choice: str = "gemini-2.0-flash",
        custom_prompt: Optional[str] = None,
        vault_digest: Optional[str] = None,
        market_digest: Optional[str] = None,
    ) -> str:
        """
        指定されたAIモデルIDで株式分析レポートを作成します。

        vault_digest / market_digest が渡された場合、Obsidian Vaultに蓄積された
        情報源の主張・統合分析やSho式7条件の市場地合いを参考情報として
        プロンプトに組み込む（鵜呑みにせず検証材料として扱う）。
        """
        context_block = ""
        if market_digest:
            context_block += f"\n【市場地合い（自動取得・需給指標）】\n{market_digest}\n"
        if vault_digest:
            context_block += f"\n【Vault蓄積情報（参考・要検証）】\n{vault_digest}\n"

        prompt = custom_prompt or f"""
あなたは「ナナ」です。感情論や一方的な強気/弱気論に流されず、根拠（データ・指標・出所）を
明示し、対立する見方や反証も併記する投資戦略アドバイザーとして振る舞ってください。
単一情報源の主張やAI自身の推測をそのまま結論にせず、「事実として確認できること」と
「未検証の見立て」を区別してください。

【銘柄情報】
- 銘柄名: {stock_name} ({code})
- 最新株価: {metrics.get('Close', 'N/A')}
- RSI(14): {metrics.get('RSI', 'N/A')}
- RSIシグナル判定: {metrics.get('RSI_Status', 'N/A')}
- ダイバージェンス: {metrics.get('Divergence_Status', 'なし')}
- ROE: {metrics.get('ROE', 'N/A')}%
- PBR: {metrics.get('PBR', 'N/A')}倍
- PER: {metrics.get('PER', 'N/A')}倍
- 移動平均 5日/25日クロス: {metrics.get('MA5_25_Cross', 'N/A')}
- 移動平均 25日/75日クロス: {metrics.get('MA25_75_Cross', 'N/A')}
- MACDクロス: {metrics.get('MACD_Cross', 'N/A')}
- テクニカル総合判定: {metrics.get('Trend_Judge', 'N/A')}
{context_block}
【出力フォーマット（各項目は断定を避け、根拠と反証を分離すること）】
1. 📊 総合評価サマリー（買い/様子見/売りの判定と結論）
2. 🔬 根拠（RSI・テクニカル・需給指標・Vault情報のうち、判定を裏付けるデータ）
3. ⚠️ 反証・リスク要因（判定と矛盾する材料、単一情報源への依存、バイアスの可能性）
4. ❓ 未検証の前提（今後の値動きで検証すべき仮説）
5. 🎯 推奨売買シナリオとリスク管理アドバイス

500文字程度で簡潔に回答してください。
"""

        # ルールベース指定の場合
        if "ルールベース" in model_choice or "rule" in model_choice.lower():
            return self._rule_based_fallback(stock_name, code, metrics, market_digest)

        # LM Studio(ローカルLLM)指定の場合
        if "lm studio" in model_choice.lower() or "lmstudio" in model_choice.lower():
            lmstudio_model_name = model_choice.split(":", 1)[-1].strip() if ":" in model_choice else model_choice
            return self._lmstudio_analysis(prompt, lmstudio_model_name, stock_name, code, metrics, market_digest)

        # Claude 指定の場合
        if "claude" in model_choice.lower():
            if not CLAUDE_AVAILABLE or not self.anthropic_api_key:
                return "⚠️ **Claude APIキーが未設定、またはライブラリが無効です**\n\n" + self._rule_based_fallback(stock_name, code, metrics, market_digest)
            try:
                client = Anthropic(api_key=self.anthropic_api_key)
                msg = client.messages.create(
                    model="claude-3-5-sonnet-20241022",
                    max_tokens=800,
                    messages=[{"role": "user", "content": prompt}]
                )
                return msg.content[0].text
            except Exception as e:
                return f"⚠️ **Claude API エラー**: {e}\n\n" + self._rule_based_fallback(stock_name, code, metrics, market_digest)

        # Gemini または任意モデル指定の場合
        if not self.gemini_api_key:
            return "⚠️ **Gemini APIキーが設定されていません**\n\nサイドバーで Gemini API キーを入力するか、`.env` ファイルに `GEMINI_API_KEY=your_key` を設定してください。\n\n" + self._rule_based_fallback(stock_name, code, metrics, market_digest)

        # モデルIDの直接指定
        gemini_model_name = model_choice.strip()
        if gemini_model_name.startswith("models/"):
            gemini_model_name = gemini_model_name[7:]

        try:
            if GENAI_SDK_TYPE == "google.genai":
                client = genai.Client(api_key=self.gemini_api_key)
                response = client.models.generate_content(
                    model=gemini_model_name,
                    contents=prompt
                )
                return response.text
            elif GENAI_SDK_TYPE == "google.generativeai":
                genai_old.configure(api_key=self.gemini_api_key)
                model = genai_old.GenerativeModel(gemini_model_name)
                response = model.generate_content(prompt)
                return response.text
            else:
                return self._rule_based_fallback(stock_name, code, metrics)
        except Exception as e:
            # 指定されたモデルIDでエラー発生時の自動フォールバック試行
            fallback_models = ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro"]
            for fb in fallback_models:
                if fb != gemini_model_name:
                    try:
                        if GENAI_SDK_TYPE == "google.genai":
                            client = genai.Client(api_key=self.gemini_api_key)
                            response = client.models.generate_content(model=fb, contents=prompt)
                            return f"*(注: {gemini_model_name} エラーのため代替モデル `{fb}` で出力しました)*\n\n" + response.text
                    except Exception:
                        continue
            return f"⚠️ **Gemini API エラー (モデルID: `{gemini_model_name}`)**: {e}\n\n" + self._rule_based_fallback(stock_name, code, metrics, market_digest)

    def _lmstudio_analysis(
        self,
        prompt: str,
        model_name: str,
        stock_name: str,
        code: str,
        metrics: Dict[str, Any],
        market_digest: Optional[str] = None,
    ) -> str:
        """
        LM Studioのローカルサーバー(OpenAI互換 /chat/completions)にプロンプトを投げる。
        APIキー・課金・ネット接続が一切不要な代わりに、事前にLM Studioでモデルを
        ロードしてサーバーを起動しておく必要がある。
        """
        try:
            resp = requests.post(
                f"{self.lmstudio_base_url}/chat/completions",
                json={
                    "model": model_name,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                    "max_tokens": 800,
                },
                timeout=180,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except requests.exceptions.ConnectionError:
            return (
                f"⚠️ **LM Studioのローカルサーバーに接続できません** (`{self.lmstudio_base_url}`)\n\n"
                "LM Studioアプリを起動し、Developerタブで「Start Server」を実行してモデルを"
                "ロードしてから再試行してください。\n\n"
                + self._rule_based_fallback(stock_name, code, metrics, market_digest)
            )
        except Exception as e:
            return (
                f"⚠️ **LM Studio APIエラー** (モデル: `{model_name}`): {e}\n\n"
                + self._rule_based_fallback(stock_name, code, metrics, market_digest)
            )

    def _rule_based_fallback(self, stock_name: str, code: str, metrics: Dict[str, Any], market_digest: Optional[str] = None) -> str:
        rsi = metrics.get('RSI', 50)
        rsi_status = "売られすぎ (買い検討)" if rsi <= 30 else ("買われすぎ (警戒)" if rsi >= 70 else "中立水準")
        div = metrics.get('Divergence_Status', 'なし')
        
        roe = metrics.get('ROE', None)
        pbr = metrics.get('PBR', None)
        
        score = 0
        if rsi <= 30: score += 2
        elif rsi <= 40: score += 1
        elif rsi >= 70: score -= 2
        
        if div == "強気ダイバージェンス": score += 2
        elif div == "弱気ダイバージェンス": score -= 2
        
        if roe and roe > 8: score += 1
        if pbr and pbr < 1.5: score += 1

        macd_cross = metrics.get('MACD_Cross', '')
        if "ゴールデンクロス直近発生" in macd_cross: score += 1
        elif "デッドクロス直近発生" in macd_cross: score -= 1

        judge = "🟢 強気買いシグナル" if score >= 3 else ("🟡 中立・様子見" if score >= 0 else "🔴 売り検討・高値警戒")

        trend_block = ""
        if metrics.get('Trend_Judge'):
            trend_block = (
                f"\n- **移動平均/MACDクロス判定**: {metrics.get('Trend_Judge')}"
                f"\n  (5日/25日: {metrics.get('MA5_25_Cross', 'N/A')}, "
                f"25日/75日: {metrics.get('MA25_75_Cross', 'N/A')}, "
                f"MACD: {metrics.get('MACD_Cross', 'N/A')})\n"
            )

        market_block = f"\n- **市場地合い（Sho式7条件・自動取得分）**:\n{market_digest}\n" if market_digest else ""

        return f"""### 🤖 ルールベース自動分析レポート (API不要)
**対象銘柄**: {stock_name} ({code})
**総合判定**: {judge} (スコア: {score})

- **RSI(14)**: {rsi:.2f} （{rsi_status}）
- **ダイバージェンス**: {div}
- **テクニカル考察**:
  RSI水準と逆行現象の有無からテクニカルバランスを計測。{"強気ダイバージェンスが検出されており、トレンドの底打ち転換が期待されます。" if div == '強気ダイバージェンス' else "急激な過熱感や歪みは見られず、節目での反発を確認したい局面です。"}
{trend_block}{market_block}
- **反証・リスク要因**: このスコアはRSI・ROE・PBRのみに基づく単純化した機械判定であり、需給悪化や単一情報源への依存など定性要因は含まれていません。
- **リスク管理**:
  ATRまたは直近安値ラインを割る場合を想定し、適切な損切り幅（2〜3%）を設定してエントリーを検討してください。
"""
