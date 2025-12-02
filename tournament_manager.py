class TournamentManager:
    """Handles tournament-specific strategy and chip management"""

    def __init__(self):
        self.starting_chips = 1000
        self.blind_level = 1
        self.blinds_schedule = [
            (10, 5),    # Level 1
            (20, 10),   # Level 2
            (50, 25),   # Level 3
            (100, 50),  # Level 4
            (200, 100), # Level 5
            (500, 250), # Level 6
            (1000, 500) # Level 7
        ]

    def get_current_blinds(self, level: int):
        """Get current blinds at tournament level"""
        if level - 1 < len(self.blinds_schedule):
            return self.blinds_schedule[level - 1]
        return self.blinds_schedule[-1]

    def calculate_icm(self, chip_stacks: list, payouts: list) -> list:
        """Calculate Independent Chip Model (ICM) chip equity"""
        if len(chip_stacks) <= 1:
            return [1.0] if chip_stacks else []
        
        total_chips = sum(chip_stacks)
        eq_values = []
        
        # Simplified ICM calculation
        for chips in chip_stacks:
            chip_equity = (chips / total_chips) if total_chips > 0 else 0
            eq_values.append(chip_equity)
        
        return eq_values

    def should_play_tight(self, my_chips: int, avg_chips: int, num_players: int) -> bool:
        """Determine if we should play tight (tournament chip preservation)"""
        chip_ratio = my_chips / avg_chips if avg_chips > 0 else 1.0
        
        # Play tight if short-stacked (< 50% of average)
        if chip_ratio < 0.5:
            return True
        
        # Play tight with many players remaining
        if num_players > 6:
            return True
        
        return False

    def get_push_fold_threshold(self, my_chips: int, blinds: tuple, num_players: int) -> float:
        """Calculate chip threshold for push/fold strategy"""
        bb = blinds[0]
        # Push if stack is less than 15 BB
        return bb * 15

    def calculate_chip_adjusted_aggression(self, my_chips: int, avg_chips: int, base_aggression: float) -> float:
        """Adjust aggression based on chip stack"""
        chip_ratio = my_chips / avg_chips if avg_chips > 0 else 1.0
        
        if chip_ratio > 2.0:
            # Chip leader - be very aggressive
            return base_aggression * 1.5
        elif chip_ratio > 1.5:
            # Above average - be aggressive
            return base_aggression * 1.2
        elif chip_ratio < 0.5:
            # Short stack - be passive, fold more
            return base_aggression * 0.5
        else:
            # Around average - play normally
            return base_aggression

    def evaluate_bubble_position(self, my_chips: int, chip_stacks: list, payout_spots: int) -> str:
        """Evaluate position relative to the bubble"""
        sorted_stacks = sorted(chip_stacks, reverse=True)
        my_position = sorted(chip_stacks, reverse=True).index(my_chips) + 1
        
        if my_position <= payout_spots:
            return "in_money"
        elif my_position == payout_spots + 1:
            return "on_bubble"
        else:
            return "pre_bubble"
