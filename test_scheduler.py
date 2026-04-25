# -*- coding: utf-8 -*-
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from algorithms import TournamentScheduler
from rules import RuleEngine, RestIntervalRule, RuleResult
from collections import defaultdict


def test_rest_interval_rule_fix():
    print("=" * 60)
    print("测试: RestIntervalRule 逻辑修复验证")
    print("=" * 60)
    
    rule = RestIntervalRule()
    schedule = []
    
    print("\n测试1: 空赛程（无比赛）")
    result = rule.check(schedule, current_round=1, team_id=0, is_home=True, opponent_id=1, config={"min_rest_days": 1})
    print(f"  空赛程检查: valid={result.valid}, score={result.score}")
    assert result.valid == True, "空赛程应该返回有效"
    assert result.score == 1.0, "空赛程应该得满分"
    print("  [OK] 空赛程验证通过")
    
    print("\n测试2: 队伍在上一轮已有比赛（gap < 0）")
    schedule = [
        {"round": 1, "home_team_id": 0, "away_team_id": 1}
    ]
    result = rule.check(schedule, current_round=1, team_id=0, is_home=True, opponent_id=2, config={"min_rest_days": 1})
    print(f"  同一轮比赛: valid={result.valid}, score={result.score}")
    assert result.valid == False, "同一轮已有比赛应该返回无效"
    print("  [OK] 同一轮比赛验证通过（返回无效）")
    
    print("\n测试3: 连续比赛（gap=0, min_rest=1）")
    schedule = [
        {"round": 1, "home_team_id": 0, "away_team_id": 1}
    ]
    result = rule.check(schedule, current_round=2, team_id=0, is_home=True, opponent_id=2, config={"min_rest_days": 1})
    print(f"  gap=0, min_rest=1: valid={result.valid}, score={result.score}")
    assert result.valid == False, "gap=0 < min_rest=1 应该返回无效"
    print("  [OK] 连续比赛验证通过（返回无效）")
    
    print("\n测试4: 休息1轮（gap=1, min_rest=1）")
    schedule = [
        {"round": 1, "home_team_id": 0, "away_team_id": 1}
    ]
    result = rule.check(schedule, current_round=3, team_id=0, is_home=True, opponent_id=2, config={"min_rest_days": 1})
    print(f"  gap=1, min_rest=1: valid={result.valid}, score={result.score}")
    assert result.valid == True, "gap=1 >= min_rest=1 应该返回有效"
    print("  [OK] 休息1轮验证通过（返回有效）")
    
    print("\n测试5: 休息多轮（gap=3, min_rest=1）")
    schedule = [
        {"round": 1, "home_team_id": 0, "away_team_id": 1}
    ]
    result = rule.check(schedule, current_round=5, team_id=0, is_home=True, opponent_id=2, config={"min_rest_days": 1})
    print(f"  gap=3, min_rest=1: valid={result.valid}, score={result.score}")
    assert result.valid == True, "gap=3 >= min_rest=1 应该返回有效"
    assert result.score > 0.7, "休息多轮应该有更高的分数"
    print("  [OK] 休息多轮验证通过")
    
    print("\n测试6: min_rest=0 允许连续比赛")
    schedule = [
        {"round": 1, "home_team_id": 0, "away_team_id": 1}
    ]
    result = rule.check(schedule, current_round=2, team_id=0, is_home=True, opponent_id=2, config={"min_rest_days": 0})
    print(f"  gap=0, min_rest=0: valid={result.valid}, score={result.score}")
    assert result.valid == True, "min_rest=0 应该允许连续比赛"
    print("  [OK] min_rest=0 验证通过")


def test_schedule_with_rest_interval():
    print("\n" + "=" * 60)
    print("测试: 使用修复后的规则生成赛程")
    print("=" * 60)
    
    scheduler = TournamentScheduler()
    rule_engine = RuleEngine()
    
    print("\n测试: 8支队伍，min_rest_days=0（允许连续比赛）")
    config_zero = {"min_rest_days": 0}
    result_zero = scheduler.schedule(8, config=config_zero, method="round_robin")
    print(f"  生成 {len(result_zero.matches)} 场比赛, {result_zero.num_rounds} 轮")
    print(f"  综合评分: {result_zero.score:.2%}")
    
    eval_zero = rule_engine.evaluate_schedule(result_zero.matches, 8, config_zero)
    rest_rule = eval_zero.get("休息间隔规则")
    if rest_rule:
        print(f"  休息间隔规则: valid={rest_rule.valid}, score={rest_rule.score:.2%}, message={rest_rule.message}")
    
    print("\n测试: 轮转法默认安排（可能导致连续比赛）")
    config_strict = {"min_rest_days": 1}
    result_strict = scheduler.schedule(8, config=config_strict, method="round_robin")
    print(f"  生成 {len(result_strict.matches)} 场比赛, {result_strict.num_rounds} 轮")
    
    eval_strict = rule_engine.evaluate_schedule(result_strict.matches, 8, config_strict)
    rest_rule = eval_strict.get("休息间隔规则")
    if rest_rule:
        print(f"  休息间隔规则: valid={rest_rule.valid}, score={rest_rule.score:.2%}, message={rest_rule.message}")
        if rest_rule.valid:
            print("  [OK] 赛程满足最小休息间隔要求")
        else:
            print("  [INFO] 轮转法可能无法满足严格的休息间隔要求")
    
    print("\n测试: 检查休息间隔计算逻辑")
    schedule = [
        {"round": 1, "home_team_id": 0, "away_team_id": 1},
        {"round": 1, "home_team_id": 2, "away_team_id": 3},
        {"round": 2, "home_team_id": 0, "away_team_id": 2},
        {"round": 2, "home_team_id": 1, "away_team_id": 3},
        {"round": 4, "home_team_id": 0, "away_team_id": 3},
        {"round": 4, "home_team_id": 1, "away_team_id": 2},
    ]
    
    eval = rule_engine.evaluate_schedule(schedule, 4, {"min_rest_days": 1})
    rest_rule = eval.get("休息间隔规则")
    if rest_rule:
        print(f"  测试赛程: valid={rest_rule.valid}, score={rest_rule.score:.2%}, message={rest_rule.message}")
        
        team_rounds = defaultdict(list)
        for match in schedule:
            team_rounds[match["home_team_id"]].append(match["round"])
            team_rounds[match["away_team_id"]].append(match["round"])
        
        print(f"  各队伍比赛轮次:")
        for team_id in sorted(team_rounds.keys()):
            rounds = sorted(team_rounds[team_id])
            gaps = [rounds[i+1] - rounds[i] - 1 for i in range(len(rounds)-1)]
            print(f"    队伍{team_id}: 轮次={rounds}, 休息间隔={gaps}")


def test_basic_scheduling():
    print("\n" + "=" * 60)
    print("测试: 基础排程功能")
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


def test_algorithm_comparison():
    print("\n" + "=" * 60)
    print("测试: 不同算法比较")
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
        test_rest_interval_rule_fix()
        test_schedule_with_rest_interval()
        test_basic_scheduling()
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
