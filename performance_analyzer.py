"""
Performance Analyzer for Poker Bot
Tracks detailed metrics and provides actionable insights for improvement.
"""

import json
import time
from datetime import datetime
from typing import Dict, List, Optional
from collections import defaultdict

class PerformanceAnalyzer:
    """Comprehensive performance tracking and analysis for poker bot."""
    
    def __init__(self):
        # Session info
        self.session_start = time.time()
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Core metrics
        self.hands_played = 0
        self.hands_won = 0
        self.starting_chips = 1000
        self.current_chips = 1000
        self.chip_history = [1000]  # Track chip count over time
        
        # Position analysis
        self.position_stats = defaultdict(lambda: {'hands': 0, 'wins': 0, 'profit': 0})
        
        # Phase analysis
        self.phase_stats = defaultdict(lambda: {'folds': 0, 'calls': 0, 'raises': 0, 'checks': 0})
        
        # Hand strength analysis
        self.hand_type_stats = defaultdict(lambda: {'played': 0, 'won': 0, 'folded': 0})
        
        # Pot size analysis
        self.small_pots_won = 0  # < 50
        self.medium_pots_won = 0  # 50-150
        self.large_pots_won = 0  # > 150
        self.small_pots_lost = 0
        self.medium_pots_lost = 0
        self.large_pots_lost = 0
        
        # Critical decision tracking
        self.all_in_calls = {'made': 0, 'won': 0}
        self.all_in_raises = {'made': 0, 'won': 0}
        self.continuation_bets = {'made': 0, 'successful': 0}
        
        # Tournament-specific metrics
        self.bubble_situations = 0  # When close to elimination
        self.bubble_survivals = 0
        self.comeback_hands = 0  # Winning when short-stacked
        
        # ICM/SPR/M-ratio usage
        self.icm_adjustments = {'conservative': 0, 'aggressive': 0}
        self.spr_decisions = {'committed': 0, 'folded': 0}
        self.m_ratio_zones = defaultdict(int)  # Track time in each zone
        
        # Opponent exploitation
        self.opponent_type_profit = defaultdict(int)
        self.opponent_type_hands = defaultdict(int)
        
        # Hourly tracking
        self.hourly_stats = []
        self.last_hour_mark = time.time()
        
        # Critical mistakes (to learn from)
        self.mistakes = []
        
    def record_hand_start(self, hand_num: int, position: str, hole_cards: List, 
                         all_chip_stacks: List[int], m_ratio: float):
        """Record the start of a new hand."""
        self.hands_played += 1
        self.position_stats[position]['hands'] += 1
        
        # Track M-ratio zone
        if m_ratio > 20:
            self.m_ratio_zones['GREEN'] += 1
        elif m_ratio > 10:
            self.m_ratio_zones['YELLOW'] += 1
        elif m_ratio > 6:
            self.m_ratio_zones['ORANGE'] += 1
        else:
            self.m_ratio_zones['RED'] += 1
        
        # Check if in bubble situation (lowest stack within 20% of our stack)
        our_chips = self.current_chips
        sorted_stacks = sorted(all_chip_stacks)
        if len(sorted_stacks) > 1:
            if our_chips < sorted_stacks[1] * 1.2:
                self.bubble_situations += 1
        
    def record_action(self, phase: str, action: str, amount: int, hand_type: str):
        """Record an action taken during a hand."""
        self.phase_stats[phase][action] += 1
        self.hand_type_stats[hand_type][action] += 1
        
        # Track specific decision types
        if action == 'raise' and amount >= self.current_chips * 0.8:
            self.all_in_raises['made'] += 1
        
        if phase == 'FLOP' and action == 'raise':
            self.continuation_bets['made'] += 1
    
    def record_hand_result(self, won: bool, pot_size: int, position: str, 
                          hand_type: str, opponent_types: Dict[str, str] = None):
        """Record the result of a hand."""
        profit = pot_size if won else 0
        
        # Update position stats
        if won:
            self.hands_won += 1
            self.position_stats[position]['wins'] += 1
            self.position_stats[position]['profit'] += profit
            self.hand_type_stats[hand_type]['won'] += 1
            
            # Pot size categorization
            if pot_size < 50:
                self.small_pots_won += 1
            elif pot_size < 150:
                self.medium_pots_won += 1
            else:
                self.large_pots_won += 1
            
            # Check for comeback
            if self.current_chips < self.starting_chips * 0.5:
                self.comeback_hands += 1
            
            # Bubble survival
            if self.bubble_situations > 0:
                self.bubble_survivals += 1
        else:
            if pot_size < 50:
                self.small_pots_lost += 1
            elif pot_size < 150:
                self.medium_pots_lost += 1
            else:
                self.large_pots_lost += 1
        
        # Track opponent type performance
        if opponent_types:
            for opp, opp_type in opponent_types.items():
                self.opponent_type_hands[opp_type] += 1
                if won:
                    self.opponent_type_profit[opp_type] += profit
        
        # Update chips and history
        self.current_chips += profit
        self.chip_history.append(self.current_chips)
        
        # Check for hourly stats
        if time.time() - self.last_hour_mark >= 3600:  # 1 hour
            self.save_hourly_stats()
            self.last_hour_mark = time.time()
    
    def record_icm_adjustment(self, conservative: bool):
        """Record when ICM causes a conservative or aggressive adjustment."""
        if conservative:
            self.icm_adjustments['conservative'] += 1
        else:
            self.icm_adjustments['aggressive'] += 1
    
    def record_spr_decision(self, committed: bool):
        """Record SPR-based commitment decision."""
        if committed:
            self.spr_decisions['committed'] += 1
        else:
            self.spr_decisions['folded'] += 1
    
    def record_mistake(self, hand_num: int, description: str, expected_ev: float, actual_ev: float):
        """Record a potential mistake for later review."""
        self.mistakes.append({
            'hand': hand_num,
            'description': description,
            'expected_ev': expected_ev,
            'actual_ev': actual_ev,
            'ev_loss': expected_ev - actual_ev
        })
    
    def save_hourly_stats(self):
        """Save hourly performance snapshot."""
        stats = {
            'timestamp': datetime.now().isoformat(),
            'hands_played': self.hands_played,
            'win_rate': self.hands_won / max(1, self.hands_played),
            'chips': self.current_chips,
            'chip_change': self.current_chips - self.starting_chips
        }
        self.hourly_stats.append(stats)
    
    def get_win_rate(self) -> float:
        """Get overall win rate."""
        return (self.hands_won / max(1, self.hands_played)) * 100
    
    def get_roi(self) -> float:
        """Get return on investment percentage."""
        return ((self.current_chips - self.starting_chips) / self.starting_chips) * 100
    
    def get_position_analysis(self) -> Dict:
        """Analyze performance by position."""
        analysis = {}
        for pos, stats in self.position_stats.items():
            hands = stats['hands']
            if hands > 0:
                analysis[pos] = {
                    'hands': hands,
                    'wins': stats['wins'],
                    'win_rate': (stats['wins'] / hands) * 100,
                    'avg_profit': stats['profit'] / hands
                }
        return analysis
    
    def get_phase_analysis(self) -> Dict:
        """Analyze actions by betting phase."""
        return dict(self.phase_stats)
    
    def get_hand_type_analysis(self) -> Dict:
        """Analyze performance by hand type."""
        analysis = {}
        for hand_type, stats in self.hand_type_stats.items():
            total = stats['played'] + stats['folded']
            if total > 0:
                analysis[hand_type] = {
                    'played': stats['played'],
                    'folded': stats['folded'],
                    'won': stats['won'],
                    'win_rate': (stats['won'] / max(1, stats['played'])) * 100,
                    'fold_rate': (stats['folded'] / total) * 100
                }
        return analysis
    
    def calculate_sharpe_ratio(self) -> float:
        """Calculate risk-adjusted return (Sharpe ratio)."""
        if len(self.chip_history) < 2:
            return 0.0
        
        # Calculate returns between each hand
        returns = []
        for i in range(1, len(self.chip_history)):
            ret = (self.chip_history[i] - self.chip_history[i-1]) / self.chip_history[i-1]
            returns.append(ret)
        
        if not returns:
            return 0.0
        
        avg_return = sum(returns) / len(returns)
        
        # Calculate standard deviation
        variance = sum((r - avg_return) ** 2 for r in returns) / len(returns)
        std_dev = variance ** 0.5
        
        if std_dev == 0:
            return 0.0
        
        return avg_return / std_dev
    
    def get_improvement_recommendations(self) -> List[str]:
        """Generate actionable recommendations based on performance data."""
        recommendations = []
        
        # Win rate analysis
        win_rate = self.get_win_rate()
        if win_rate < 30:
            recommendations.append("⚠️ Win rate is low (<30%). Consider tightening starting hand requirements.")
        elif win_rate > 60:
            recommendations.append("🎯 Win rate is high (>60%). Consider widening range to maximize profit.")
        
        # Position analysis
        pos_analysis = self.get_position_analysis()
        if 'early' in pos_analysis and pos_analysis['early']['win_rate'] > 50:
            recommendations.append("💡 Strong early position play. Consider opening wider from EP.")
        if 'late' in pos_analysis and pos_analysis['late']['win_rate'] < 40:
            recommendations.append("⚠️ Weak late position play. You should exploit position advantage more.")
        
        # Pot size analysis
        total_small = self.small_pots_won + self.small_pots_lost
        total_large = self.large_pots_won + self.large_pots_lost
        if total_large > 0 and (self.large_pots_won / total_large) < 0.4:
            recommendations.append("⚠️ Losing too many large pots. Improve big bet/all-in decisions.")
        
        # ICM usage
        icm_total = self.icm_adjustments['conservative'] + self.icm_adjustments['aggressive']
        if icm_total > 0 and self.icm_adjustments['conservative'] / icm_total > 0.8:
            recommendations.append("💡 ICM making you too conservative. Consider tournament stage.")
        
        # M-ratio zones
        if self.m_ratio_zones['RED'] > self.hands_played * 0.3:
            recommendations.append("⚠️ Spending too much time in RED zone (M<6). Play more aggressively earlier.")
        
        # Comeback ability
        if self.comeback_hands > 5:
            recommendations.append("🎯 Good short-stack play! You've won " + str(self.comeback_hands) + " comeback hands.")
        
        # Bubble play
        if self.bubble_situations > 0:
            survival_rate = (self.bubble_survivals / self.bubble_situations) * 100
            if survival_rate < 50:
                recommendations.append("⚠️ Weak bubble play ({}% survival). Focus on ICM pressure.".format(int(survival_rate)))
        
        # Opponent exploitation
        for opp_type, profit in self.opponent_type_profit.items():
            hands = self.opponent_type_hands[opp_type]
            if hands > 10:
                avg_profit = profit / hands
                if avg_profit < -5:
                    recommendations.append(f"⚠️ Losing to {opp_type} opponents (${avg_profit:.1f}/hand). Adjust strategy.")
                elif avg_profit > 10:
                    recommendations.append(f"🎯 Crushing {opp_type} opponents (${avg_profit:.1f}/hand). Good exploitation!")
        
        # Risk management
        sharpe = self.calculate_sharpe_ratio()
        if sharpe < -0.5:
            recommendations.append("⚠️ High volatility with negative returns. Reduce variance in plays.")
        elif sharpe > 1.0:
            recommendations.append("🎯 Excellent risk-adjusted returns! (Sharpe: {:.2f})".format(sharpe))
        
        return recommendations
    
    def print_performance_report(self):
        """Print comprehensive performance report."""
        print("\n" + "="*70)
        print("📊 COMPREHENSIVE PERFORMANCE REPORT")
        print("="*70)
        
        # Session info
        duration = time.time() - self.session_start
        print(f"\n⏱️  Session Duration: {int(duration//60)}m {int(duration%60)}s")
        print(f"   Hands Played: {self.hands_played}")
        print(f"   Hands/Hour: {int((self.hands_played / max(duration, 1)) * 3600)}")
        
        # Core metrics
        win_rate = self.get_win_rate()
        roi = self.get_roi()
        sharpe = self.calculate_sharpe_ratio()
        
        print(f"\n🎯 Core Metrics:")
        print(f"   Win Rate: {win_rate:.1f}% ({self.hands_won}/{self.hands_played})")
        print(f"   ROI: {roi:+.1f}% (${self.current_chips - self.starting_chips:+d})")
        print(f"   Sharpe Ratio: {sharpe:.2f} (risk-adjusted performance)")
        
        # Position analysis
        print(f"\n📍 Position Performance:")
        pos_analysis = self.get_position_analysis()
        for pos in ['early', 'middle', 'late']:
            if pos in pos_analysis:
                stats = pos_analysis[pos]
                print(f"   {pos.capitalize():8s}: {stats['win_rate']:5.1f}% win rate | "
                      f"${stats['avg_profit']:+6.2f}/hand | {stats['hands']} hands")
        
        # Pot size performance
        print(f"\n💰 Pot Size Performance:")
        small_total = self.small_pots_won + self.small_pots_lost
        medium_total = self.medium_pots_won + self.medium_pots_lost
        large_total = self.large_pots_won + self.large_pots_lost
        
        if small_total > 0:
            print(f"   Small (<$50):  {self.small_pots_won}/{small_total} ({(self.small_pots_won/small_total*100):.1f}%)")
        if medium_total > 0:
            print(f"   Medium ($50-150): {self.medium_pots_won}/{medium_total} ({(self.medium_pots_won/medium_total*100):.1f}%)")
        if large_total > 0:
            print(f"   Large (>$150): {self.large_pots_won}/{large_total} ({(self.large_pots_won/large_total*100):.1f}%)")
        
        # Tournament-specific metrics
        print(f"\n🏆 Tournament Metrics:")
        print(f"   Bubble Situations: {self.bubble_situations}")
        if self.bubble_situations > 0:
            print(f"   Bubble Survivals: {self.bubble_survivals} ({(self.bubble_survivals/self.bubble_situations*100):.1f}%)")
        print(f"   Comeback Hands: {self.comeback_hands}")
        
        # M-ratio zones
        print(f"\n📊 M-Ratio Time Distribution:")
        total_zone_hands = sum(self.m_ratio_zones.values())
        for zone in ['GREEN', 'YELLOW', 'ORANGE', 'RED']:
            if zone in self.m_ratio_zones:
                pct = (self.m_ratio_zones[zone] / max(1, total_zone_hands)) * 100
                print(f"   {zone:7s} (M>20/10/6/<6): {pct:5.1f}%")
        
        # ICM/SPR usage
        print(f"\n🧮 Advanced Metrics Usage:")
        icm_total = self.icm_adjustments['conservative'] + self.icm_adjustments['aggressive']
        if icm_total > 0:
            print(f"   ICM Adjustments: {icm_total} ({(self.icm_adjustments['conservative']/icm_total*100):.1f}% conservative)")
        spr_total = self.spr_decisions['committed'] + self.spr_decisions['folded']
        if spr_total > 0:
            print(f"   SPR Decisions: {spr_total} ({(self.spr_decisions['committed']/spr_total*100):.1f}% committed)")
        
        # Opponent exploitation
        if self.opponent_type_profit:
            print(f"\n🎭 Opponent Type Performance:")
            for opp_type in ['TAG', 'LAG', 'Fish', 'Rock']:
                if opp_type in self.opponent_type_profit:
                    hands = self.opponent_type_hands[opp_type]
                    profit = self.opponent_type_profit[opp_type]
                    if hands > 0:
                        print(f"   vs {opp_type:4s}: ${profit:+6.1f} profit | ${(profit/hands):+5.1f}/hand | {hands} hands")
        
        # Recommendations
        recommendations = self.get_improvement_recommendations()
        if recommendations:
            print(f"\n💡 IMPROVEMENT RECOMMENDATIONS:")
            for i, rec in enumerate(recommendations, 1):
                print(f"   {i}. {rec}")
        
        print("\n" + "="*70 + "\n")
    
    def save_to_file(self):
        """Save performance data to JSON file for later analysis."""
        data = {
            'session_id': self.session_id,
            'session_start': datetime.fromtimestamp(self.session_start).isoformat(),
            'hands_played': self.hands_played,
            'hands_won': self.hands_won,
            'win_rate': self.get_win_rate(),
            'roi': self.get_roi(),
            'sharpe_ratio': self.calculate_sharpe_ratio(),
            'starting_chips': self.starting_chips,
            'final_chips': self.current_chips,
            'chip_history': self.chip_history,
            'position_stats': dict(self.position_stats),
            'phase_stats': dict(self.phase_stats),
            'hand_type_stats': dict(self.hand_type_stats),
            'pot_size_performance': {
                'small_won': self.small_pots_won,
                'small_lost': self.small_pots_lost,
                'medium_won': self.medium_pots_won,
                'medium_lost': self.medium_pots_lost,
                'large_won': self.large_pots_won,
                'large_lost': self.large_pots_lost
            },
            'tournament_metrics': {
                'bubble_situations': self.bubble_situations,
                'bubble_survivals': self.bubble_survivals,
                'comeback_hands': self.comeback_hands
            },
            'm_ratio_zones': dict(self.m_ratio_zones),
            'icm_adjustments': dict(self.icm_adjustments),
            'spr_decisions': dict(self.spr_decisions),
            'opponent_type_profit': dict(self.opponent_type_profit),
            'opponent_type_hands': dict(self.opponent_type_hands),
            'mistakes': self.mistakes,
            'recommendations': self.get_improvement_recommendations()
        }
        
        filename = f"logs/performance_{self.session_id}.json"
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"📁 Performance data saved to: {filename}")
