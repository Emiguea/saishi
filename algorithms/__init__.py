from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
import random
from collections import defaultdict
from rules import RuleEngine


@dataclass
class ScheduleResult:
    matches: List[Dict]
    score: float
    num_rounds: int
    details: Dict[str, float]


class MatchGenerator:
    @staticmethod
    def generate_all_matchups(num_teams: int) -> List[Tuple[int, int]]:
        matchups = []
        for i in range(num_teams):
            for j in range(i + 1, num_teams):
                matchups.append((i, j))
        return matchups
    
    @staticmethod
    def generate_round_robin_pairs(num_teams: int, round_num: int) -> List[Tuple[int, int]]:
        if num_teams % 2 == 1:
            teams = list(range(num_teams)) + [None]
            actual_teams = num_teams + 1
        else:
            teams = list(range(num_teams))
            actual_teams = num_teams
        
        fixed = teams[0]
        rotating = teams[1:]
        
        shift = round_num - 1
        rotated = rotating[-shift:] + rotating[:-shift] if shift > 0 else rotating
        
        new_teams = [fixed] + rotated
        
        pairs = []
        for i in range(actual_teams // 2):
            team1 = new_teams[i]
            team2 = new_teams[actual_teams - 1 - i]
            if team1 is not None and team2 is not None:
                if round_num % 2 == 1:
                    pairs.append((team1, team2))
                else:
                    pairs.append((team2, team1))
        
        return pairs


class RoundRobinScheduler:
    def __init__(self, rule_engine: RuleEngine = None):
        self.rule_engine = rule_engine or RuleEngine()
    
    def schedule(self, num_teams: int, config: Dict = None) -> ScheduleResult:
        if num_teams < 2:
            return ScheduleResult(matches=[], score=0.0, num_rounds=0, details={})
        
        matches = []
        num_rounds = num_teams - 1 if num_teams % 2 == 0 else num_teams
        
        for round_num in range(1, num_rounds + 1):
            pairs = MatchGenerator.generate_round_robin_pairs(num_teams, round_num)
            for home, away in pairs:
                matches.append({
                    "round": round_num,
                    "home_team_id": home,
                    "away_team_id": away,
                })
        
        score = self.rule_engine.get_overall_score(matches, num_teams, config)
        details = self.rule_engine.evaluate_schedule(matches, num_teams, config)
        details_scores = {k: v.score for k, v in details.items()}
        
        return ScheduleResult(
            matches=matches,
            score=score,
            num_rounds=num_rounds,
            details=details_scores
        )


class GreedyOptimizer:
    def __init__(self, rule_engine: RuleEngine = None):
        self.rule_engine = rule_engine or RuleEngine()
    
    def _get_available_teams(self, schedule: List[Dict], current_round: int, 
                              num_teams: int) -> Set[int]:
        used_teams = set()
        for match in schedule:
            if match["round"] == current_round:
                used_teams.add(match["home_team_id"])
                used_teams.add(match["away_team_id"])
        
        return set(range(num_teams)) - used_teams
    
    def _get_possible_pairs(self, schedule: List[Dict], available_teams: Set[int],
                            current_round: int, config: Dict) -> List[Tuple[int, int, float, bool]]:
        teams_list = list(available_teams)
        possible_pairs = []
        
        for i in range(len(teams_list)):
            for j in range(i + 1, len(teams_list)):
                team1 = teams_list[i]
                team2 = teams_list[j]
                
                already_played = False
                for match in schedule:
                    if (match["home_team_id"] == team1 and match["away_team_id"] == team2) or \
                       (match["home_team_id"] == team2 and match["away_team_id"] == team1):
                        already_played = True
                        break
                
                if already_played:
                    continue
                
                valid1, score1, _ = self.rule_engine.check_match(
                    schedule, current_round, team1, team2, True, config
                )
                valid2, score2, _ = self.rule_engine.check_match(
                    schedule, current_round, team2, team1, False, config
                )
                
                if valid1 and valid2:
                    possible_pairs.append((team1, team2, score1, True))
                    possible_pairs.append((team2, team1, score2, False))
        
        possible_pairs.sort(key=lambda x: x[2], reverse=True)
        return possible_pairs
    
    def optimize_round_robin(self, base_schedule: List[Dict], num_teams: int, 
                              config: Dict = None, iterations: int = 100) -> List[Dict]:
        if not base_schedule:
            return []
        
        config = config or {}
        best_schedule = base_schedule.copy()
        best_score = self.rule_engine.get_overall_score(best_schedule, num_teams, config)
        
        matches_by_round = defaultdict(list)
        for match in best_schedule:
            matches_by_round[match["round"]].append(match)
        
        rounds = sorted(matches_by_round.keys())
        
        for _ in range(iterations):
            for round_num in rounds:
                round_matches = matches_by_round[round_num]
                
                for i in range(len(round_matches)):
                    for j in range(i + 1, len(round_matches)):
                        match1 = round_matches[i].copy()
                        match2 = round_matches[j].copy()
                        
                        new_match1 = {
                            "round": round_num,
                            "home_team_id": match1["home_team_id"],
                            "away_team_id": match2["home_team_id"],
                        }
                        new_match2 = {
                            "round": round_num,
                            "home_team_id": match1["away_team_id"],
                            "away_team_id": match2["away_team_id"],
                        }
                        
                        temp_schedule = []
                        for r in rounds:
                            if r != round_num:
                                temp_schedule.extend(matches_by_round[r])
                        
                        temp_schedule.append(new_match1)
                        temp_schedule.append(new_match2)
                        
                        for m in matches_by_round[round_num]:
                            if m != match1 and m != match2:
                                temp_schedule.append(m.copy())
                        
                        new_score = self.rule_engine.get_overall_score(temp_schedule, num_teams, config)
                        
                        if new_score > best_score + 0.001:
                            best_score = new_score
                            best_schedule = temp_schedule.copy()
                            
                            matches_by_round = defaultdict(list)
                            for match in best_schedule:
                                matches_by_round[match["round"]].append(match)
        
        return best_schedule
    
    def _swap_home_away(self, schedule: List[Dict], num_teams: int,
                        config: Dict = None) -> List[Dict]:
        if not schedule:
            return []
        
        config = config or {}
        best_schedule = schedule.copy()
        best_score = self.rule_engine.get_overall_score(best_schedule, num_teams, config)
        
        improved = True
        while improved:
            improved = False
            
            for idx, match in enumerate(best_schedule):
                new_match = {
                    "round": match["round"],
                    "home_team_id": match["away_team_id"],
                    "away_team_id": match["home_team_id"],
                }
                
                temp_schedule = best_schedule.copy()
                temp_schedule[idx] = new_match
                
                new_score = self.rule_engine.get_overall_score(temp_schedule, num_teams, config)
                
                if new_score > best_score + 0.001:
                    best_score = new_score
                    best_schedule = temp_schedule
                    improved = True
        
        return best_schedule
    
    def schedule(self, num_teams: int, config: Dict = None) -> ScheduleResult:
        if num_teams < 2:
            return ScheduleResult(matches=[], score=0.0, num_rounds=0, details={})
        
        config = config or {}
        
        rr_scheduler = RoundRobinScheduler(self.rule_engine)
        base_result = rr_scheduler.schedule(num_teams, config)
        
        if not base_result.matches:
            return base_result
        
        optimized = self.optimize_round_robin(base_result.matches, num_teams, config, iterations=50)
        optimized = self._swap_home_away(optimized, num_teams, config)
        
        num_rounds = max(m["round"] for m in optimized) if optimized else 0
        score = self.rule_engine.get_overall_score(optimized, num_teams, config)
        details = self.rule_engine.evaluate_schedule(optimized, num_teams, config)
        details_scores = {k: v.score for k, v in details.items()}
        
        return ScheduleResult(
            matches=optimized,
            score=score,
            num_rounds=num_rounds,
            details=details_scores
        )


class TournamentScheduler:
    def __init__(self):
        self.rule_engine = RuleEngine()
        self.round_robin = RoundRobinScheduler(self.rule_engine)
        self.greedy_optimizer = GreedyOptimizer(self.rule_engine)
    
    def schedule(self, num_teams: int, config: Dict = None,
                 method: str = "hybrid") -> ScheduleResult:
        config = config or {}
        
        if method == "round_robin":
            return self.round_robin.schedule(num_teams, config)
        elif method == "backtrack":
            return self.greedy_optimizer.schedule(num_teams, config)
        elif method == "hybrid":
            result_rr = self.round_robin.schedule(num_teams, config)
            result_opt = self.greedy_optimizer.schedule(num_teams, config)
            
            if result_opt.score >= result_rr.score:
                return result_opt
            return result_rr
        else:
            raise ValueError(f"Unknown method: {method}")
    
    def schedule_with_venues(self, num_teams: int, num_venues: int,
                              config: Dict = None, method: str = "hybrid") -> ScheduleResult:
        result = self.schedule(num_teams, config, method)
        
        if not result.matches:
            return result
        
        matches_by_round = defaultdict(list)
        for match in result.matches:
            matches_by_round[match["round"]].append(match)
        
        for round_num, matches in matches_by_round.items():
            for idx, match in enumerate(matches):
                venue_id = idx % num_venues
                match["venue_id"] = venue_id
        
        return result
