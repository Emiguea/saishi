import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for, flash
from typing import List, Dict
from collections import defaultdict
import tempfile

from algorithms import TournamentScheduler
from rules import RuleEngine
from exporters import ExcelExporter
from models import init_db, get_db, Team, Venue, Match, TournamentConfig, SessionLocal

app = Flask(__name__)
app.secret_key = 'tournament_scheduler_secret_key_2026'

scheduler = TournamentScheduler()
rule_engine = RuleEngine()
exporter = ExcelExporter()


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/schedule', methods=['GET', 'POST'])
def schedule():
    if request.method == 'POST':
        num_teams = int(request.form.get('num_teams', 8))
        num_venues = int(request.form.get('num_venues', 2))
        method = request.form.get('method', 'hybrid')
        
        config = {
            'min_rest_days': int(request.form.get('min_rest_days', 1)),
            'max_consecutive_home': int(request.form.get('max_consecutive_home', 2)),
            'max_consecutive_away': int(request.form.get('max_consecutive_away', 2)),
            'max_home_away_diff': int(request.form.get('max_home_away_diff', 2)),
        }
        
        team_names = {}
        for i in range(num_teams):
            name = request.form.get(f'team_{i}', f'队伍{i+1}')
            if name.strip():
                team_names[i] = name.strip()
        
        venue_names = {}
        for i in range(num_venues):
            name = request.form.get(f'venue_{i}', f'场地{i+1}')
            if name.strip():
                venue_names[i] = name.strip()
        
        try:
            result = scheduler.schedule_with_venues(num_teams, num_venues, config, method)
            
            if not result.matches:
                flash('无法生成有效的赛程安排！', 'error')
                return redirect(url_for('index'))
            
            matches_by_round = defaultdict(list)
            for match in result.matches:
                home_name = team_names.get(match['home_team_id'], f"队伍{match['home_team_id'] + 1}")
                away_name = team_names.get(match['away_team_id'], f"队伍{match['away_team_id'] + 1}")
                venue_id = match.get('venue_id')
                venue_name = venue_names.get(venue_id, f"场地{venue_id + 1}") if venue_id is not None else ""
                
                matches_by_round[match['round']].append({
                    'home_team': home_name,
                    'away_team': away_name,
                    'venue': venue_name,
                    'home_team_id': match['home_team_id'],
                    'away_team_id': match['away_team_id'],
                })
            
            evaluation = rule_engine.evaluate_schedule(result.matches, num_teams, config)
            evaluation_data = {k: {'valid': v.valid, 'score': v.score, 'message': v.message} 
                             for k, v in evaluation.items()}
            
            matchup_map = {}
            for match in result.matches:
                home = match['home_team_id']
                away = match['away_team_id']
                round_num = match['round']
                matchup_map[(home, away)] = {'round': round_num, 'is_home': True}
                matchup_map[(away, home)] = {'round': round_num, 'is_home': False}
            
            team_stats = defaultdict(lambda: {'home': 0, 'away': 0, 'sequence': []})
            for match in result.matches:
                team_stats[match['home_team_id']]['home'] += 1
                team_stats[match['home_team_id']]['sequence'].append((match['round'], 'H'))
                team_stats[match['away_team_id']]['away'] += 1
                team_stats[match['away_team_id']]['sequence'].append((match['round'], 'A'))
            
            stats_data = []
            for team_id in range(num_teams):
                stats = team_stats[team_id]
                home_count = stats['home']
                away_count = stats['away']
                diff = abs(home_count - away_count)
                
                sequence = sorted(stats['sequence'], key=lambda x: x[0])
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
                
                stats_data.append({
                    'team_name': team_names.get(team_id, f'队伍{team_id + 1}'),
                    'home_count': home_count,
                    'away_count': away_count,
                    'diff': diff,
                    'max_consec_home': max_consec_home,
                    'max_consec_away': max_consec_away,
                })
            
            return render_template(
                'schedule.html',
                num_teams=num_teams,
                num_venues=num_venues,
                method=method,
                matches_by_round=dict(matches_by_round),
                num_rounds=result.num_rounds,
                score=result.score,
                details=result.details,
                evaluation=evaluation_data,
                team_names=team_names,
                venue_names=venue_names,
                matchup_map=matchup_map,
                stats_data=stats_data,
            )
            
        except Exception as e:
            flash(f'生成赛程时出错: {str(e)}', 'error')
            return redirect(url_for('index'))
    
    return redirect(url_for('index'))


@app.route('/export/excel', methods=['POST'])
def export_excel():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        matches = data.get('matches', [])
        num_teams = data.get('num_teams', 8)
        team_names = data.get('team_names', {})
        venue_names = data.get('venue_names', {})
        export_type = data.get('export_type', 'all')
        
        team_names_converted = {int(k): v for k, v in team_names.items()}
        venue_names_converted = {int(k): v for k, v in venue_names.items()}
        
        with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
            tmp_path = tmp.name
        
        if export_type == 'by_round':
            output_path = exporter.export_by_round(matches, team_names_converted, venue_names_converted, tmp_path)
        elif export_type == 'by_team':
            output_path = exporter.export_by_team(matches, num_teams, team_names_converted, venue_names_converted, tmp_path)
        elif export_type == 'matrix':
            output_path = exporter.export_matrix(matches, num_teams, team_names_converted, tmp_path)
        else:
            output_path = exporter.export_all(matches, num_teams, team_names_converted, venue_names_converted, tmp_path)
        
        return send_file(
            output_path,
            as_attachment=True,
            download_name=f'tournament_schedule_{export_type}.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/teams', methods=['GET', 'POST', 'DELETE'])
def manage_teams():
    db = next(get_db())
    
    if request.method == 'GET':
        teams = db.query(Team).all()
        return jsonify([{'id': t.id, 'name': t.name, 'short_name': t.short_name} for t in teams])
    
    elif request.method == 'POST':
        data = request.get_json()
        team = Team(name=data['name'], short_name=data.get('short_name'))
        db.add(team)
        db.commit()
        return jsonify({'id': team.id, 'name': team.name}), 201
    
    elif request.method == 'DELETE':
        team_id = request.args.get('id')
        if team_id:
            team = db.query(Team).filter(Team.id == int(team_id)).first()
            if team:
                db.delete(team)
                db.commit()
                return jsonify({'message': 'Deleted'})
        return jsonify({'error': 'Team not found'}), 404


@app.route('/api/venues', methods=['GET', 'POST', 'DELETE'])
def manage_venues():
    db = next(get_db())
    
    if request.method == 'GET':
        venues = db.query(Venue).all()
        return jsonify([{'id': v.id, 'name': v.name, 'capacity': v.capacity} for v in venues])
    
    elif request.method == 'POST':
        data = request.get_json()
        venue = Venue(name=data['name'], capacity=data.get('capacity'))
        db.add(venue)
        db.commit()
        return jsonify({'id': venue.id, 'name': venue.name}), 201
    
    elif request.method == 'DELETE':
        venue_id = request.args.get('id')
        if venue_id:
            venue = db.query(Venue).filter(Venue.id == int(venue_id)).first()
            if venue:
                db.delete(venue)
                db.commit()
                return jsonify({'message': 'Deleted'})
        return jsonify({'error': 'Venue not found'}), 404


if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
