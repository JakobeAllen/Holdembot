"""
Test position-based opening ranges
"""
from hand_evaluator import HandEvaluator

def test_position_ranges():
    evaluator = HandEvaluator()
    
    # Test hands
    test_hands = [
        (["As", "Ah"], "Pocket Aces"),
        (["Ks", "Qh"], "KQ offsuit"),
        (["9s", "9h"], "Pocket Nines"),
        (["7s", "7h"], "Pocket Sevens"),
        (["As", "2s"], "A2 suited"),
        (["6s", "5s"], "65 suited"),
        (["Js", "8h"], "J8 offsuit"),
    ]
    
    positions = [
        (0, "Early"),
        (1, "Middle"),
        (2, "Late/Button"),
    ]
    
    print("\n" + "="*70)
    print("POSITION-BASED OPENING RANGES TEST")
    print("="*70)
    
    for hand, desc in test_hands:
        notation = evaluator.get_hand_notation(hand)
        print(f"\n{desc} ({notation}):")
        print("-" * 50)
        
        for pos, pos_name in positions:
            # Test opening (no raise)
            can_open = evaluator.is_playable_hand(hand, pos, 3, facing_raise=False)
            
            # Test defending (facing raise)
            can_defend = evaluator.is_playable_hand(hand, pos, 3, facing_raise=True)
            
            # Get position multiplier
            mult = evaluator.get_position_multiplier(pos, 3)
            
            print(f"  {pos_name:15} | Open: {str(can_open):5} | Defend: {str(can_defend):5} | Mult: {mult:.2f}x")
    
    print("\n" + "="*70)
    print("EXPECTED BEHAVIOR:")
    print("- Premium hands (AA, KK, etc.) playable from all positions")
    print("- Medium hands (77, A2s) only playable from middle/late")
    print("- Weak suited connectors (65s) only playable from late")
    print("- Tighter ranges when facing a raise")
    print("- Position multiplier increases from early (0.85x) to late (1.15x)")
    print("="*70 + "\n")

if __name__ == "__main__":
    test_position_ranges()
