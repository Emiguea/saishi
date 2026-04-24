# -*- coding: utf-8 -*-
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from algorithms import TournamentScheduler
from rules import RuleEngine
from collections import defaultdict

def test_basic_scheduling():
    print("=" * 60)
    print("测试1: 基础排程功能测试")
    print("=" * 60)
    
    scheduler = TournamentScheduler()
    
    for num_teams in [4, 6, 8]:
        print(f"\n测试 {num_teams} 支队伍的排程...")
        result = scheduler.schedule(num_teams, method="hybrid")
        
        assert len(result.matches) > 0, f"{num_teams} 支队伍排程失败"
        print(f"  [OK] 成功生成 {len(result.matches)} 场比赛")
        
        expected_matches = num_teams * (num_teams - 1) // 2
        assert len(result.matches) == expected_matches, \
            f"比赛场数错误: 预期 {expected_matches}, 实际 {len(result.matches)}"
        print(f"  [OK] 比赛场数正确: {len(result.matches)} 场 (预期 {expected_matches})")
        
        matchups = set()
        for match in result.matches:
            pair = tuple(sorted([match["home_team_id"], match["away_team_id"]]))
            matchups.add(pair)
        
        assert len(matchups) == expected_matches, \
            f"唯一对阵数错误: 预期 {expected_matches}, 实际 {len(matchups)}"
        print(f"  [OK] 所有队伍恰好交锋一次")
        
        print(f"  [INFO] 综合评分: {result.score:.2%}")
    
    print("\n[OK] 基础排程测试通过!")

def test_fairness_rules():
    print("\n" + "=" * 60)
    print("测试2: 公平性规则测试")
    print("=" * 60)
    
    rule_engine = RuleEngine()
    scheduler = TournamentScheduler()
    
    num_teams = 8
    result = scheduler.schedule(num_teams, method="hybrid")
    
    print(f"\n评估 {num_teams} 支队伍赛程的公平性...")
    
    evaluation = rule_engine.evaluate_schedule(result.matches, num_teams)
    
    for rule_name, result_eval in evaluation.items():
        status = "[OK]" if result_eval.valid else "[WARN]"
        print(f"  {status} {rule_name}: {result_eval.score:.2%} - {result_eval.message}")
    
    overall_score = rule_engine.get_overall_score(result.matches, num_teams)
    print(f"\n  [INFO] 综合公平性评分: {overall_score:.2%}")
    
    print("\n[OK] 公平性规则测试完成!")

def test_home_away_balance():
    print("\n" + "=" * 60)
    print("测试3: 主客场均衡测试")
    print("=" * 60)
    
    scheduler = TournamentScheduler()
    
    num_teams = 8
    result = scheduler.schedule(num_teams, method="hybrid")
    
    home_counts = defaultdict(int)
    away_counts = defaultdict(int)
    
    for match in result.matches:
        home_counts[match["home_team_id"]] += 1
        away_counts[match["away_team_id"]] += 1
    
    print(f"\n{num_teams} 支队伍的主客场统计:")
    print("-" * 40)
    
    max_diff = 0
    for team_id in range(num_teams):
        home = home_counts[team_id]
        away = away_counts[team_id]
        diff = abs(home - away)
        max_diff = max(max_diff, diff)
        
        status = "[OK]" if diff <= 1 else "[WARN]" if diff <= 2 else "[FAIL]"
        print(f"  {status} 队伍{team_id+1}: 主场{home}次, 客场{away}次, 差值{diff}")
    
    print("-" * 40)
    print(f"  [INFO] 最大主客场差: {max_diff}")
    
    if max_diff <= 2:
        print("[OK] 主客场均衡测试通过!")
    else:
        print("[WARN] 主客场差值较大")

def test_round_robin_method():
    print("\n" + "=" * 60)
    print("测试4: 轮转法排程测试")
    print("=" * 60)
    
    scheduler = TournamentScheduler()
    
    num_teams = 8
    result = scheduler.schedule(num_teams, method="round_robin")
    
    print(f"\n轮转法生成 {num_teams} 支队伍赛程:")
    print(f"  [INFO] 总轮数: {result.num_rounds}")
    print(f"  [INFO] 总比赛数: {len(result.matches)}")
    print(f"  [INFO] 综合评分: {result.score:.2%}")
    
    matches_by_round = defaultdict(list)
    for match in result.matches:
        matches_by_round[match["round"]].append(match)
    
    print(f"\n每轮比赛安排:")
    for round_num in sorted(matches_by_round.keys()):
        round_matches = matches_by_round[round_num]
        print(f"  第{round_num}轮: {len(round_matches)} 场比赛")
    
    print("\n[OK] 轮转法测试完成!")

def test_venue_scheduling():
    print("\n" + "=" * 60)
    print("测试5: 场地分配测试")
    print("=" * 60)
    
    scheduler = TournamentScheduler()
    
    num_teams = 8
    num_venues = 2
    
    print(f"\n{num_teams} 支队伍, {num_venues} 个场地的排程...")
    
    result = scheduler.schedule_with_venues(num_teams, num_venues)
    
    venue_usage = defaultdict(int)
    for match in result.matches:
        venue_id = match.get("venue_id")
        if venue_id is not None:
            venue_usage[venue_id] += 1
    
    print(f"  [INFO] 总比赛数: {len(result.matches)}")
    print(f"  [INFO] 场地使用情况:")
    for venue_id, count in sorted(venue_usage.items()):
        print(f"    场地{venue_id + 1}: {count} 场比赛")
    
    print("\n[OK] 场地分配测试完成!")

def test_algorithm_comparison():
    print("\n" + "=" * 60)
    print("测试6: 不同算法比较")
    print("=" * 60)
    
    scheduler = TournamentScheduler()
    num_teams = 8
    
    print(f"\n{num_teams} 支队伍 - 不同算法比较:")
    print("-" * 60)
    print(f"{'算法':<15} {'评分':<10} {'轮数':<6} {'比赛数':<6}")
    print("-" * 60)
    
    methods = ["round_robin", "hybrid"]
    results = {}
    
    for method in methods:
        result = scheduler.schedule(num_teams, method=method)
        results[method] = result
        
        method_name = {
            "round_robin": "轮转法",
            "hybrid": "混合算法",
            "backtrack": "回溯法"
        }.get(method, method)
        
        print(f"{method_name:<15} {result.score:.2%}{'':<4} {result.num_rounds:<6} {len(result.matches):<6}")
    
    print("-" * 60)
    
    best_method = max(results.keys(), key=lambda m: results[m].score)
    print(f"\n[INFO] 最佳算法: {best_method} (评分: {results[best_method].score:.2%})")
    
    print("\n[OK] 算法比较测试完成!")

def main():
    print("循环赛日程自动生成系统 - 功能测试")
    print("=" * 60)
    
    try:
        test_basic_scheduling()
        test_fairness_rules()
        test_home_away_balance()
        test_round_robin_method()
        test_venue_scheduling()
        test_algorithm_comparison()
        
        print("\n" + "=" * 60)
        print("[OK] 所有测试完成!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n[FAIL] 测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
