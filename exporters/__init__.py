from typing import List, Dict, Optional
from collections import defaultdict
from datetime import datetime
import os

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


class ExcelExporter:
    def __init__(self):
        if not HAS_OPENPYXL:
            raise ImportError("openpyxl is required for Excel export. Install with: pip install openpyxl")
        
        self.header_font = Font(bold=True, size=12)
        self.subheader_font = Font(bold=True, size=11)
        self.center_alignment = Alignment(horizontal='center', vertical='center')
        self.thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        self.header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
        self.alt_fill = PatternFill(start_color='D9E2F3', end_color='D9E2F3', fill_type='solid')
    
    def _set_column_widths(self, ws, widths: List[int]):
        for idx, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(idx)].width = width
    
    def _format_header_cell(self, cell):
        cell.font = self.header_font
        cell.alignment = self.center_alignment
        cell.border = self.thin_border
        cell.fill = self.header_fill
    
    def _format_data_cell(self, cell, is_alt: bool = False):
        cell.alignment = self.center_alignment
        cell.border = self.thin_border
        if is_alt:
            cell.fill = self.alt_fill
    
    def export_by_round(self, matches: List[Dict], teams: Optional[Dict[int, str]] = None,
                        venues: Optional[Dict[int, str]] = None, 
                        output_path: str = "tournament_schedule.xlsx") -> str:
        teams = teams or {}
        venues = venues or {}
        
        wb = Workbook()
        ws = wb.active
        ws.title = "赛程表(按轮次)"
        
        headers = ["轮次", "主队", "VS", "客队", "场地"]
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            self._format_header_cell(cell)
        
        self._set_column_widths(ws, [10, 20, 8, 20, 20])
        
        matches_by_round = defaultdict(list)
        for match in matches:
            matches_by_round[match["round"]].append(match)
        
        row = 2
        for round_num in sorted(matches_by_round.keys()):
            round_matches = matches_by_round[round_num]
            for idx, match in enumerate(round_matches):
                is_alt = row % 2 == 0
                
                home_id = match["home_team_id"]
                away_id = match["away_team_id"]
                home_name = teams.get(home_id, f"队伍{home_id + 1}")
                away_name = teams.get(away_id, f"队伍{away_id + 1}")
                
                venue_id = match.get("venue_id")
                venue_name = venues.get(venue_id, f"场地{venue_id + 1}") if venue_id is not None else ""
                
                ws.cell(row=row, column=1, value=round_num if idx == 0 else "")
                ws.cell(row=row, column=2, value=home_name)
                ws.cell(row=row, column=3, value="VS")
                ws.cell(row=row, column=4, value=away_name)
                ws.cell(row=row, column=5, value=venue_name)
                
                for col in range(1, 6):
                    self._format_data_cell(ws.cell(row=row, column=col), is_alt)
                
                row += 1
        
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=1)
        
        output_path = os.path.abspath(output_path)
        wb.save(output_path)
        return output_path
    
    def export_by_team(self, matches: List[Dict], num_teams: int,
                       teams: Optional[Dict[int, str]] = None,
                       venues: Optional[Dict[int, str]] = None,
                       output_path: str = "tournament_schedule.xlsx") -> str:
        teams = teams or {}
        venues = venues or {}
        
        wb = Workbook()
        
        for team_id in range(num_teams):
            ws = wb.create_sheet(f"队伍{team_id + 1}赛程")
            
            team_name = teams.get(team_id, f"队伍{team_id + 1}")
            ws.cell(row=1, column=1, value=f"{team_name} 赛程表")
            ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=5)
            ws.cell(row=1, column=1).font = Font(bold=True, size=14)
            ws.cell(row=1, column=1).alignment = self.center_alignment
            
            headers = ["轮次", "对手", "主客场", "场地", "状态"]
            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=2, column=col, value=header)
                self._format_header_cell(cell)
            
            self._set_column_widths(ws, [10, 20, 12, 20, 12])
            
            team_matches = []
            for match in matches:
                if match["home_team_id"] == team_id:
                    opp_id = match["away_team_id"]
                    opp_name = teams.get(opp_id, f"队伍{opp_id + 1}")
                    team_matches.append({
                        "round": match["round"],
                        "opponent": opp_name,
                        "home_away": "主场",
                        "venue_id": match.get("venue_id")
                    })
                elif match["away_team_id"] == team_id:
                    opp_id = match["home_team_id"]
                    opp_name = teams.get(opp_id, f"队伍{opp_id + 1}")
                    team_matches.append({
                        "round": match["round"],
                        "opponent": opp_name,
                        "home_away": "客场",
                        "venue_id": match.get("venue_id")
                    })
            
            team_matches.sort(key=lambda x: x["round"])
            
            row = 3
            for match in team_matches:
                is_alt = row % 2 == 0
                venue_id = match.get("venue_id")
                venue_name = venues.get(venue_id, f"场地{venue_id + 1}") if venue_id is not None else ""
                
                ws.cell(row=row, column=1, value=match["round"])
                ws.cell(row=row, column=2, value=match["opponent"])
                ws.cell(row=row, column=3, value=match["home_away"])
                ws.cell(row=row, column=4, value=venue_name)
                ws.cell(row=row, column=5, value="未开始")
                
                for col in range(1, 6):
                    self._format_data_cell(ws.cell(row=row, column=col), is_alt)
                
                row += 1
        
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]
        
        output_path = os.path.abspath(output_path)
        wb.save(output_path)
        return output_path
    
    def export_matrix(self, matches: List[Dict], num_teams: int,
                      teams: Optional[Dict[int, str]] = None,
                      output_path: str = "tournament_matrix.xlsx") -> str:
        teams = teams or {}
        
        wb = Workbook()
        ws = wb.active
        ws.title = "对阵矩阵"
        
        ws.cell(row=1, column=1, value="对阵矩阵")
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=num_teams + 1)
        ws.cell(row=1, column=1).font = Font(bold=True, size=14)
        ws.cell(row=1, column=1).alignment = self.center_alignment
        
        for col in range(num_teams):
            team_name = teams.get(col, f"队伍{col + 1}")
            cell = ws.cell(row=2, column=col + 2, value=team_name)
            self._format_header_cell(cell)
            ws.column_dimensions[get_column_letter(col + 2)].width = 15
        
        for row in range(num_teams):
            team_name = teams.get(row, f"队伍{row + 1}")
            cell = ws.cell(row=row + 3, column=1, value=team_name)
            self._format_header_cell(cell)
        ws.column_dimensions['A'].width = 15
        
        matchup_map = {}
        for match in matches:
            home = match["home_team_id"]
            away = match["away_team_id"]
            round_num = match["round"]
            matchup_map[(home, away)] = {"round": round_num, "is_home": True}
            matchup_map[(away, home)] = {"round": round_num, "is_home": False}
        
        for i in range(num_teams):
            for j in range(num_teams):
                cell = ws.cell(row=i + 3, column=j + 2)
                is_alt = (i + j) % 2 == 0
                
                if i == j:
                    cell.value = "-"
                    cell.fill = PatternFill(start_color='D3D3D3', end_color='D3D3D3', fill_type='solid')
                elif (i, j) in matchup_map:
                    info = matchup_map[(i, j)]
                    if info["is_home"]:
                        cell.value = f"R{info['round']}(主)"
                        cell.fill = PatternFill(start_color='E2EFDA', end_color='E2EFDA', fill_type='solid')
                    else:
                        cell.value = f"R{info['round']}(客)"
                        cell.fill = PatternFill(start_color='FCE4D6', end_color='FCE4D6', fill_type='solid')
                else:
                    cell.value = ""
                
                cell.alignment = self.center_alignment
                cell.border = self.thin_border
        
        output_path = os.path.abspath(output_path)
        wb.save(output_path)
        return output_path
    
    def export_all(self, matches: List[Dict], num_teams: int,
                   teams: Optional[Dict[int, str]] = None,
                   venues: Optional[Dict[int, str]] = None,
                   output_path: str = "tournament_complete.xlsx") -> str:
        teams = teams or {}
        venues = venues or {}
        
        wb = Workbook()
        
        ws_round = wb.active
        ws_round.title = "总赛程表"
        
        headers = ["轮次", "主队", "VS", "客队", "场地"]
        for col, header in enumerate(headers, 1):
            cell = ws_round.cell(row=1, column=col, value=header)
            self._format_header_cell(cell)
        self._set_column_widths(ws_round, [10, 20, 8, 20, 20])
        
        matches_by_round = defaultdict(list)
        for match in matches:
            matches_by_round[match["round"]].append(match)
        
        row = 2
        for round_num in sorted(matches_by_round.keys()):
            for idx, match in enumerate(matches_by_round[round_num]):
                is_alt = row % 2 == 0
                home_id = match["home_team_id"]
                away_id = match["away_team_id"]
                home_name = teams.get(home_id, f"队伍{home_id + 1}")
                away_name = teams.get(away_id, f"队伍{away_id + 1}")
                venue_id = match.get("venue_id")
                venue_name = venues.get(venue_id, f"场地{venue_id + 1}") if venue_id is not None else ""
                
                ws_round.cell(row=row, column=1, value=round_num if idx == 0 else "")
                ws_round.cell(row=row, column=2, value=home_name)
                ws_round.cell(row=row, column=3, value="VS")
                ws_round.cell(row=row, column=4, value=away_name)
                ws_round.cell(row=row, column=5, value=venue_name)
                
                for col in range(1, 6):
                    self._format_data_cell(ws_round.cell(row=row, column=col), is_alt)
                row += 1
        
        ws_matrix = wb.create_sheet("对阵矩阵")
        
        ws_matrix.cell(row=1, column=1, value="对阵矩阵")
        ws_matrix.merge_cells(start_row=1, start_column=1, end_row=1, end_column=num_teams + 1)
        ws_matrix.cell(row=1, column=1).font = Font(bold=True, size=14)
        ws_matrix.cell(row=1, column=1).alignment = self.center_alignment
        
        for col in range(num_teams):
            team_name = teams.get(col, f"队伍{col + 1}")
            cell = ws_matrix.cell(row=2, column=col + 2, value=team_name)
            self._format_header_cell(cell)
            ws_matrix.column_dimensions[get_column_letter(col + 2)].width = 12
        
        for row_idx in range(num_teams):
            team_name = teams.get(row_idx, f"队伍{row_idx + 1}")
            cell = ws_matrix.cell(row=row_idx + 3, column=1, value=team_name)
            self._format_header_cell(cell)
        ws_matrix.column_dimensions['A'].width = 12
        
        matchup_map = {}
        for match in matches:
            home = match["home_team_id"]
            away = match["away_team_id"]
            round_num = match["round"]
            matchup_map[(home, away)] = {"round": round_num, "is_home": True}
            matchup_map[(away, home)] = {"round": round_num, "is_home": False}
        
        for i in range(num_teams):
            for j in range(num_teams):
                cell = ws_matrix.cell(row=i + 3, column=j + 2)
                if i == j:
                    cell.value = "-"
                    cell.fill = PatternFill(start_color='D3D3D3', end_color='D3D3D3', fill_type='solid')
                elif (i, j) in matchup_map:
                    info = matchup_map[(i, j)]
                    if info["is_home"]:
                        cell.value = f"R{info['round']}主"
                        cell.fill = PatternFill(start_color='E2EFDA', end_color='E2EFDA', fill_type='solid')
                    else:
                        cell.value = f"R{info['round']}客"
                        cell.fill = PatternFill(start_color='FCE4D6', end_color='FCE4D6', fill_type='solid')
                else:
                    cell.value = ""
                cell.alignment = self.center_alignment
                cell.border = self.thin_border
        
        ws_stats = wb.create_sheet("统计信息")
        
        ws_stats.cell(row=1, column=1, value="赛程统计信息")
        ws_stats.merge_cells(start_row=1, start_column=1, end_row=1, end_column=5)
        ws_stats.cell(row=1, column=1).font = Font(bold=True, size=14)
        ws_stats.cell(row=1, column=1).alignment = self.center_alignment
        
        stats_headers = ["队伍", "主场数", "客场数", "主场差", "连续主场", "连续客场"]
        for col, header in enumerate(stats_headers, 1):
            cell = ws_stats.cell(row=2, column=col, value=header)
            self._format_header_cell(cell)
        self._set_column_widths(ws_stats, [15, 10, 10, 10, 12, 12])
        
        team_stats = defaultdict(lambda: {"home": 0, "away": 0, "sequence": []})
        for match in matches:
            team_stats[match["home_team_id"]]["home"] += 1
            team_stats[match["home_team_id"]]["sequence"].append((match["round"], "H"))
            team_stats[match["away_team_id"]]["away"] += 1
            team_stats[match["away_team_id"]]["sequence"].append((match["round"], "A"))
        
        row = 3
        for team_id in range(num_teams):
            stats = team_stats[team_id]
            home_count = stats["home"]
            away_count = stats["away"]
            diff = abs(home_count - away_count)
            
            sequence = sorted(stats["sequence"], key=lambda x: x[0])
            max_consec_home = 0
            max_consec_away = 0
            current_home = 0
            current_away = 0
            
            for _, typ in sequence:
                if typ == "H":
                    current_home += 1
                    current_away = 0
                    max_consec_home = max(max_consec_home, current_home)
                else:
                    current_away += 1
                    current_home = 0
                    max_consec_away = max(max_consec_away, current_away)
            
            is_alt = row % 2 == 0
            team_name = teams.get(team_id, f"队伍{team_id + 1}")
            
            ws_stats.cell(row=row, column=1, value=team_name)
            ws_stats.cell(row=row, column=2, value=home_count)
            ws_stats.cell(row=row, column=3, value=away_count)
            ws_stats.cell(row=row, column=4, value=diff)
            ws_stats.cell(row=row, column=5, value=max_consec_home)
            ws_stats.cell(row=row, column=6, value=max_consec_away)
            
            for col in range(1, 7):
                self._format_data_cell(ws_stats.cell(row=row, column=col), is_alt)
            row += 1
        
        output_path = os.path.abspath(output_path)
        wb.save(output_path)
        return output_path
