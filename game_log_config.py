"""
Game Logging Configuration for Texas Hold'em Bot
Official Tournament Requirements (Nov 25, 2025)

This module configures comprehensive logging for:
- All player actions (fold, call, raise, check)
- Hand cards and community cards
- Decision rationale (hand strength, equity)
- Game state (pot, blinds, chip counts)
- Showdown results
- Tournament progression
"""

import logging
import json
from datetime import datetime

def setup_game_logger(player_name='bot', log_dir='logs'):
    """
    Set up comprehensive game logging
    
    Creates two logs:
    1. game_log.txt - Human-readable game narrative
    2. game_data.json - Structured data for analysis
    """
    import os
    os.makedirs(log_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    # Human-readable log
    game_logger = logging.getLogger(f'{player_name}_game')
    game_logger.setLevel(logging.INFO)
    game_handler = logging.FileHandler(f'{log_dir}/game_log_{timestamp}.txt')
    game_handler.setFormatter(logging.Formatter(
        '%(asctime)s | %(message)s',
        datefmt='%H:%M:%S'
    ))
    game_logger.addHandler(game_handler)
    
    # Decision log for analysis
    decision_logger = logging.getLogger(f'{player_name}_decisions')
    decision_logger.setLevel(logging.INFO)
    decision_handler = logging.FileHandler(f'{log_dir}/decisions_{timestamp}.log')
    decision_handler.setFormatter(logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s'
    ))
    decision_logger.addHandler(decision_handler)
    
    return game_logger, decision_logger


def log_hand_start(logger, hand_num, hole_cards, position, chips):
    """Log the start of a new hand"""
    logger.info(f"{'='*60}")
    logger.info(f"HAND #{hand_num} START")
    logger.info(f"Hole Cards: {hole_cards}")
    logger.info(f"Position: {position} | Chips: ${chips}")
    logger.info(f"{'='*60}")


def log_action(logger, action, amount, phase, hand_strength, pot, to_call):
    """Log a player action with context"""
    logger.info(
        f"{phase} | ACTION: {action.upper()} "
        f"${amount if amount > 0 else ''} | "
        f"Strength: {hand_strength:.2f} | "
        f"Pot: ${pot} | To Call: ${to_call}"
    )


def log_showdown(logger, winner, pot, winning_hand, our_cards, board):
    """Log showdown results"""
    logger.info(f"{'='*60}")
    logger.info(f"SHOWDOWN RESULT")
    logger.info(f"Winner: {winner} | Pot: ${pot}")
    logger.info(f"Winning Hand: {winning_hand}")
    logger.info(f"Our Cards: {our_cards}")
    logger.info(f"Board: {board}")
    logger.info(f"{'='*60}\n")


def log_tournament_end(logger, hands_played, final_chips, win_rate):
    """Log final tournament statistics"""
    logger.info(f"\n{'='*60}")
    logger.info(f"TOURNAMENT ENDED")
    logger.info(f"Hands Played: {hands_played}")
    logger.info(f"Final Chips: ${final_chips}")
    logger.info(f"Win Rate: {win_rate:.1f}%")
    logger.info(f"{'='*60}")
