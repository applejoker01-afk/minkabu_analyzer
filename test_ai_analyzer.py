import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.ai_analyzer import MultiAIAnalyzer

def main():
    analyzer = MultiAIAnalyzer()
    
    metrics = {
        'Close': 3000,
        'RSI': 28.5,
        'RSI_Status': '売られすぎ',
        'Divergence_Status': '強気ダイバージェンス',
        'ROE': 10.5,
        'PBR': 1.1
    }
    
    print("=== ルールベース動作テスト ===")
    res_rule = analyzer.generate_analysis("トヨタ自動車", "7203", metrics, model_choice="ルールベース (API不要)")
    print(res_rule)

if __name__ == "__main__":
    main()
