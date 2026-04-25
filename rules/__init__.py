from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from collections import defaultdict

@dataclass
class RuleResult:
    valid: bool
    score: float
    message: str = ""

class FairnessRule:
    def name(self) -> str:
        raise NotImplementedError
    
    def check(self, schedule: List[Dict], current_round: int, team_id: int, 
              is_home: bool, opponent_id: int, config: Dict) -> RuleResult:
        raise NotImplementedError
    
    def evaluate_schedule(self, schedule: List[Dict], num_teams: int, config: Dict) -> RuleResult:
        raise NotImplementedError

class CompleteMatchupsRule(FairnessRule):
    def name(self) -> str:
        return "完整对阵规则"
    
    def check(self, schedule: List[Dict], current_round: int, team_id: int, 
              is_home: bool, opponent_id: int, config: Dict) -> RuleResult:
        for match in schedule:
            if (match["home_team_id"] == team_id and match["away_team_id"] == opponent_id) or \
               (match["home_team_id"] == opponent_id and match["away_team_id"] == team_id):
                return RuleResult(valid=False, score=0.0, 
                                message=f"队伍 {team_id} 与 {opponent_id} 已经对阵过")
        return RuleResult(valid=True, score=1.0)
    
    def evaluate_schedule(self, schedule: List[Dict], num_teams: int, config: Dict) -> RuleResult:
        expected_matches = num_teams * (num_teams - 1) // 2
        actual_matches = len(schedule)
        
        matchups = set()
        for match in schedule:
            pair = tuple(sorted([match["home_team_id"], match["away_team_id"]]))
            matchups.add(pair)
        
        unique_matchups = len(matchups)
        valid = unique_matchups == expected_matches
        score = unique_matchups / expected_matches if expected_matches > 0 else 0.0
        
        return RuleResult(
            valid=valid,
            score=score,
            message=f"完整对阵: {unique_matchups}/{expected_matches}"
        )

class HomeAwayBalanceRule(FairnessRule):
    def name(self) -> str:
        return "主客场均衡规则"
    
    def check(self, schedule: List[Dict], current_round: int, team_id: int, 
              is_home: bool, opponent_id: int, config: Dict) -> RuleResult:
        home_count = sum(1 for m in schedule if m["home_team_id"] == team_id)
        away_count = sum(1 for m in schedule if m["away_team_id"] == team_id)
        
        max_diff = config.get("max_home_away_diff", 2)
        new_home = home_count + (1 if is_home else 0)
        new_away = away_count + (0 if is_home else 1)
        
        diff = abs(new_home - new_away)
        valid = diff <= max_diff
        score = 1.0 - (diff / max_diff) if max_diff > 0 else 1.0
        
        return RuleResult(
            valid=valid,
            score=max(0.0, score),
            message=f"主客场差: {diff}" if not valid else ""
        )
    
    def evaluate_schedule(self, schedule: List[Dict], num_teams: int, config: Dict) -> RuleResult:
        team_stats = defaultdict(lambda: {"home": 0, "away": 0})
        
        for match in schedule:
            team_stats[match["home_team_id"]]["home"] += 1
            team_stats[match["away_team_id"]]["away"] += 1
        
        total_diff = 0
        max_diff = 0
        for team_id in range(num_teams):
            stats = team_stats.get(team_id, {"home": 0, "away": 0})
            diff = abs(stats["home"] - stats["away"])
            total_diff += diff
            max_diff = max(max_diff, diff)
        
        expected_matches_per_team = num_teams - 1
        ideal_diff_per_team = 0 if expected_matches_per_team % 2 == 0 else 1
        max_possible_diff = expected_matches_per_team
        
        score = 1.0 - (total_diff / (num_teams * max_possible_diff)) if num_teams > 0 else 0.0
        valid = max_diff <= config.get("max_home_away_diff", 2)
        
        return RuleResult(
            valid=valid,
            score=max(0.0, score),
            message=f"最大主客场差: {max_diff}"
        )

class RestIntervalRule(FairnessRule):
    def name(self) -> str:
        return "休息间隔规则"
    
    def check(self, schedule: List[Dict], current_round: int, team_id: int, 
              is_home: bool, opponent_id: int, config: Dict) -> RuleResult:
        min_rest = config.get("min_rest_days", 1)
        
        team_rounds = []
        for match in schedule:
            if match["home_team_id"] == team_id or match["away_team_id"] == team_id:
                team_rounds.append(match["round"])
        
        if not team_rounds:
            return RuleResult(valid=True, score=1.0)
        
        last_round = max(team_rounds)
        gap = current_round - last_round - 1
        
        if gap < 0:
            return RuleResult(
                valid=False,
                score=0.0,
                message=f"队伍 {team_id} 在第 {last_round} 轮已有比赛"
            )
        
        valid = gap >= min_rest
        if min_rest == 0:
            score = 1.0
        else:
            if gap >= min_rest:
                excess_gap = gap - min_rest
                ideal_gap = min_rest * 2
                score = min(1.0, 0.7 + 0.3 * (excess_gap / ideal_gap) if ideal_gap > 0 else 1.0)
            else:
                score = gap / min_rest
        
        if not valid:
            return RuleResult(
                valid=False,
                score=score,
                message=f"休息间隔不足: 实际 {gap} 轮, 要求至少 {min_rest} 轮"
            )
        
        return RuleResult(
            valid=True,
            score=score,
            message=f"休息间隔: {gap} 轮 (要求至少 {min_rest} 轮)"
        )
    
    def evaluate_schedule(self, schedule: List[Dict], num_teams: int, config: Dict) -> RuleResult:
        min_rest = config.get("min_rest_days", 1)
        
        team_rounds = defaultdict(list)
        for match in schedule:
            team_rounds[match["home_team_id"]].append(match["round"])
            team_rounds[match["away_team_id"]].append(match["round"])
        
        min_gaps = []
        all_gaps = []
        for team_id in range(num_teams):
            rounds = sorted(team_rounds.get(team_id, []))
            if len(rounds) >= 2:
                gaps = [rounds[i+1] - rounds[i] - 1 for i in range(len(rounds)-1)]
                if gaps:
                    min_gaps.append(min(gaps))
                    all_gaps.extend(gaps)
        
        if not min_gaps:
            return RuleResult(valid=True, score=1.0, message="无休息间隔问题")
        
        avg_min_gap = sum(min_gaps) / len(min_gaps)
        violations = sum(1 for g in min_gaps if g < min_rest)
        valid = violations == 0
        
        if min_rest == 0:
            score = 1.0
        else:
            total_score = 0
            for g in all_gaps:
                if g >= min_rest:
                    excess_gap = g - min_rest
                    ideal_gap = min_rest * 2
                    gap_score = min(1.0, 0.7 + 0.3 * (excess_gap / ideal_gap) if ideal_gap > 0 else 1.0)
                else:
                    gap_score = g / min_rest
                total_score += gap_score
            score = total_score / len(all_gaps) if all_gaps else 0.0
        
        if violations > 0:
            return RuleResult(
                valid=valid,
                score=max(0.0, score),
                message=f"最小休息间隔违规: {violations} 支队伍, 平均最小休息间隔: {avg_min_gap:.1f} 轮"
            )
        
        return RuleResult(
            valid=valid,
            score=max(0.0, score),
            message=f"平均最小休息间隔: {avg_min_gap:.1f} 轮 (要求至少 {min_rest} 轮)"
        )

class ConsecutiveHomeAwayRule(FairnessRule):
    def name(self) -> str:
        return "连续主客场限制规则"
    
    def check(self, schedule: List[Dict], current_round: int, team_id: int, 
              is_home: bool, opponent_id: int, config: Dict) -> RuleResult:
        max_consecutive = config.get("max_consecutive_home", 2)
        
        team_matches = []
        for match in schedule:
            if match["home_team_id"] == team_id:
                team_matches.append((match["round"], "home"))
            elif match["away_team_id"] == team_id:
                team_matches.append((match["round"], "away"))
        
        team_matches.sort(key=lambda x: x[0])
        
        consecutive_count = 0
        current_type = None
        
        for _, match_type in team_matches:
            if match_type == current_type:
                consecutive_count += 1
            else:
                consecutive_count = 1
                current_type = match_type
        
        new_type = "home" if is_home else "away"
        if new_type == current_type:
            new_consecutive = consecutive_count + 1
        else:
            new_consecutive = 1
        
        valid = new_consecutive <= max_consecutive
        score = 1.0 - (new_consecutive - 1) / max_consecutive if max_consecutive > 0 else 1.0
        
        return RuleResult(
            valid=valid,
            score=max(0.0, score),
            message=f"连续{('主场' if is_home else '客场')}数: {new_consecutive}" if not valid else ""
        )
    
    def evaluate_schedule(self, schedule: List[Dict], num_teams: int, config: Dict) -> RuleResult:
        max_consecutive = config.get("max_consecutive_home", 2)
        
        team_sequences = defaultdict(list)
        for match in schedule:
            team_sequences[match["home_team_id"]].append((match["round"], "home"))
            team_sequences[match["away_team_id"]].append((match["round"], "away"))
        
        max_consecutive_found = 0
        total_violations = 0
        
        for team_id in range(num_teams):
            matches = sorted(team_sequences.get(team_id, []), key=lambda x: x[0])
            if not matches:
                continue
            
            current_type = matches[0][1]
            count = 1
            
            for i in range(1, len(matches)):
                if matches[i][1] == current_type:
                    count += 1
                else:
                    max_consecutive_found = max(max_consecutive_found, count)
                    if count > max_consecutive:
                        total_violations += count - max_consecutive
                    current_type = matches[i][1]
                    count = 1
            
            max_consecutive_found = max(max_consecutive_found, count)
            if count > max_consecutive:
                total_violations += count - max_consecutive
        
        valid = max_consecutive_found <= max_consecutive
        score = 1.0 - (total_violations / (num_teams * 5)) if num_teams > 0 else 1.0
        
        return RuleResult(
            valid=valid,
            score=max(0.0, score),
            message=f"最大连续主客场: {max_consecutive_found}"
        )

class RuleEngine:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.rules: List[FairnessRule] = [
            CompleteMatchupsRule(),
            HomeAwayBalanceRule(),
            RestIntervalRule(),
            ConsecutiveHomeAwayRule(),
        ]
        self.rule_weights: Dict[str, float] = {
            "完整对阵规则": 1.0,
            "主客场均衡规则": 0.8,
            "休息间隔规则": 0.9,
            "连续主客场限制规则": 0.7,
        }
    
    def add_rule(self, rule: FairnessRule, weight: float = 1.0):
        self.rules.append(rule)
        self.rule_weights[rule.name()] = weight
    
    def check_match(self, schedule: List[Dict], current_round: int, 
                    team1_id: int, team2_id: int, team1_is_home: bool,
                    config: Dict = None) -> Tuple[bool, float, List[str]]:
        merged_config = {**self.config, **(config or {})}
        
        all_valid = True
        total_score = 0.0
        messages = []
        
        for rule in self.rules:
            result = rule.check(
                schedule=schedule,
                current_round=current_round,
                team_id=team1_id,
                is_home=team1_is_home,
                opponent_id=team2_id,
                config=merged_config
            )
            
            if not result.valid:
                all_valid = False
            
            weight = self.rule_weights.get(rule.name(), 1.0)
            total_score += result.score * weight
            
            if result.message:
                messages.append(f"[{rule.name()}] {result.message}")
        
        return all_valid, total_score, messages
    
    def check_match_reverse(self, schedule: List[Dict], current_round: int,
                            team1_id: int, team2_id: int, config: Dict = None) -> Tuple[bool, float, List[str]]:
        valid1, score1, msg1 = self.check_match(
            schedule, current_round, team1_id, team2_id, True, config
        )
        valid2, score2, msg2 = self.check_match(
            schedule, current_round, team2_id, team1_id, False, config
        )
        
        return (valid1 and valid2), (score1 + score2) / 2, msg1 + msg2
    
    def evaluate_schedule(self, schedule: List[Dict], num_teams: int, 
                          config: Dict = None) -> Dict[str, RuleResult]:
        merged_config = {**self.config, **(config or {})}
        
        results = {}
        for rule in self.rules:
            result = rule.evaluate_schedule(schedule, num_teams, merged_config)
            results[rule.name()] = result
        
        return results
    
    def get_overall_score(self, schedule: List[Dict], num_teams: int,
                          config: Dict = None) -> float:
        results = self.evaluate_schedule(schedule, num_teams, config)
        
        total_score = 0.0
        total_weight = 0.0
        
        for rule_name, result in results.items():
            weight = self.rule_weights.get(rule_name, 1.0)
            total_score += result.score * weight
            total_weight += weight
        
        return total_score / total_weight if total_weight > 0 else 0.0
