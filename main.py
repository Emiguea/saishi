import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import TournamentScheduler, ScheduleResult
from rules import RuleEngine
from exporters import ExcelExporter
from models import init_db, get_db, Team, Venue, Match, SessionLocal
from typing import Dict, List, Optional
import argparse


class TournamentManager:
    def __init__(self):
        self.scheduler = TournamentScheduler()
        self.rule_engine = RuleEngine()
        self.exporter = ExcelExporter()
    
    def generate_schedule(self, num_teams: int, num_venues: int = 1, 
                          config: Dict = None, method: str = "hybrid",
                          team_names: Dict[int, str] = None,
                          venue_names: Dict[int, str] = None) -> ScheduleResult:
        team_names = team_names or {}
        venue_names = venue_names or {}
        config = config or {}
        
        print(f"开始生成赛程...")
        print(f"队伍数量: {num_teams}, 场地数量: {num_venues}")
        print(f"排程方法: {method}")
        print(f"配置参数: {config}")
        
        result = self.scheduler.schedule_with_venues(num_teams, num_venues, config, method)
        
        if not result.matches:
            print("错误: 无法生成有效的赛程安排！")
            return result
        
        print(f"\n✅ 赛程生成成功！")
        print(f"总轮数: {result.num_rounds}")
        print(f"总比赛场数: {len(result.matches)}")
        print(f"综合评分: {result.score:.2%}")
        
        print(f"\n📊 详细评分:")
        for rule_name, score in result.details.items():
            print(f"  - {rule_name}: {score:.2%}")
        
        return result
    
    def display_schedule(self, result: ScheduleResult, 
                        team_names: Dict[int, str] = None,
                        venue_names: Dict[int, str] = None):
        if not result.matches:
            print("没有赛程可显示")
            return
        
        team_names = team_names or {}
        venue_names = venue_names or {}
        
        from collections import defaultdict
        matches_by_round = defaultdict(list)
        
        for match in result.matches:
            matches_by_round[match["round"]].append(match)
        
        print("\n" + "="*60)
        print("📅 详细赛程表")
        print("="*60)
        
        for round_num in sorted(matches_by_round.keys()):
            print(f"\n第 {round_num} 轮:")
            print("-" * 40)
            
            for idx, match in enumerate(matches_by_round[round_num], 1):
                home_id = match["home_team_id"]
                away_id = match["away_team_id"]
                home_name = team_names.get(home_id, f"队伍{home_id + 1}")
                away_name = team_names.get(away_id, f"队伍{away_id + 1}")
                
                venue_id = match.get("venue_id")
                venue_name = venue_names.get(venue_id, f"场地{venue_id + 1}") if venue_id is not None else ""
                
                print(f"  {idx}. {home_name} vs {away_name} [{venue_name}]")
    
    def export_to_excel(self, result: ScheduleResult, num_teams: int,
                        output_path: str = "tournament_schedule.xlsx",
                        team_names: Dict[int, str] = None,
                        venue_names: Dict[int, str] = None,
                        export_type: str = "all") -> str:
        if not result.matches:
            print("没有赛程可导出")
            return ""
        
        team_names = team_names or {}
        venue_names = venue_names or {}
        
        print(f"\n📥 导出赛程到 Excel: {output_path}")
        
        try:
            if export_type == "by_round":
                path = self.exporter.export_by_round(
                    result.matches, team_names, venue_names, output_path
                )
            elif export_type == "by_team":
                path = self.exporter.export_by_team(
                    result.matches, num_teams, team_names, venue_names, output_path
                )
            elif export_type == "matrix":
                path = self.exporter.export_matrix(
                    result.matches, num_teams, team_names, output_path
                )
            else:
                path = self.exporter.export_all(
                    result.matches, num_teams, team_names, venue_names, output_path
                )
            
            print(f"✅ 导出成功: {path}")
            return path
            
        except Exception as e:
            print(f"❌ 导出失败: {e}")
            return ""
    
    def save_to_database(self, result: ScheduleResult, 
                         team_names: Dict[int, str] = None,
                         venue_names: Dict[int, str] = None):
        if not result.matches:
            print("没有赛程可保存")
            return
        
        team_names = team_names or {}
        venue_names = venue_names or {}
        
        print(f"\n💾 保存赛程到数据库...")
        
        try:
            db = next(get_db())
            
            teams_map = {}
            for i, name in team_names.items():
                team = db.query(Team).filter(Team.name == name).first()
                if not team:
                    team = Team(name=name)
                    db.add(team)
                    db.flush()
                teams_map[i] = team
            
            venues_map = {}
            for i, name in venue_names.items():
                venue = db.query(Venue).filter(Venue.name == name).first()
                if not venue:
                    venue = Venue(name=name)
                    db.add(venue)
                    db.flush()
                venues_map[i] = venue
            
            for match in result.matches:
                home_team = teams_map.get(match["home_team_id"])
                away_team = teams_map.get(match["away_team_id"])
                venue = venues_map.get(match.get("venue_id"))
                
                if home_team and away_team:
                    db_match = Match(
                        round=match["round"],
                        home_team_id=home_team.id,
                        away_team_id=away_team.id,
                        venue_id=venue.id if venue else None
                    )
                    db.add(db_match)
            
            db.commit()
            print("✅ 保存成功！")
            
        except Exception as e:
            print(f"❌ 保存失败: {e}")
            db.rollback()


def main():
    parser = argparse.ArgumentParser(
        description="循环赛日程自动生成系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py --teams 8 --venues 2
  python main.py --teams 6 --method backtrack --export schedule.xlsx
  python main.py --teams 10 --config min_rest_days=1 max_consecutive_home=2
        """
    )
    
    parser.add_argument("--teams", "-t", type=int, default=8, help="参赛队伍数量 (默认: 8)")
    parser.add_argument("--venues", "-v", type=int, default=2, help="可用场地数量 (默认: 2)")
    parser.add_argument("--method", "-m", default="hybrid", 
                       choices=["hybrid", "round_robin", "backtrack"],
                       help="排程算法 (默认: hybrid 混合算法)")
    parser.add_argument("--export", "-e", default=None, help="导出 Excel 文件路径")
    parser.add_argument("--export-type", default="all",
                       choices=["all", "by_round", "by_team", "matrix"],
                       help="导出类型 (默认: all)")
    parser.add_argument("--config", "-c", nargs="*", default=[],
                       help="配置参数, 格式: key=value, 例如: min_rest_days=1")
    parser.add_argument("--web", action="store_true", help="启动 Web 服务")
    parser.add_argument("--port", "-p", type=int, default=5000, help="Web 服务端口 (默认: 5000)")
    parser.add_argument("--no-display", action="store_true", help="不显示赛程详情")
    parser.add_argument("--save-db", action="store_true", help="保存到数据库")
    
    args = parser.parse_args()
    
    config = {}
    for item in args.config:
        if "=" in item:
            key, value = item.split("=", 1)
            try:
                config[key] = int(value)
            except ValueError:
                config[key] = value
    
    team_names = {i: f"队伍{i+1}" for i in range(args.teams)}
    venue_names = {i: f"场地{i+1}" for i in range(args.venues)}
    
    if args.web:
        print(f"🌐 启动 Web 服务，端口: {args.port}")
        print(f"   访问地址: http://localhost:{args.port}")
        init_db()
        from web.app import app
        app.run(debug=True, host="0.0.0.0", port=args.port)
        return
    
    manager = TournamentManager()
    init_db()
    
    result = manager.generate_schedule(
        num_teams=args.teams,
        num_venues=args.venues,
        config=config,
        method=args.method,
        team_names=team_names,
        venue_names=venue_names
    )
    
    if not result.matches:
        print("\n错误: 赛程生成失败！")
        return
    
    if not args.no_display:
        manager.display_schedule(result, team_names, venue_names)
    
    if args.export:
        manager.export_to_excel(
            result, args.teams, args.export, 
            team_names, venue_names, args.export_type
        )
    
    if args.save_db:
        manager.save_to_database(result, team_names, venue_names)


if __name__ == "__main__":
    main()
