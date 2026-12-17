import 'package:flutter_test/flutter_test.dart';
import 'package:galactik_football/core/format.dart';
import 'package:galactik_football/data/models.dart';
import 'package:galactik_football/l10n/gen/app_localizations_ar.dart';
import 'package:galactik_football/l10n/gen/app_localizations_en.dart';

Map<String, dynamic> _stats() => {
      'meta': {'duration_analyzed_s': 30.0},
      'possession': {'team_0': 77.1, 'team_1': 22.9},
      'teams': {
        'team_0': {
          'possession_pct': 77.1,
          'total_distance_m': 1043.0,
          'sprints': 1,
          'passes': {'attempted': 10, 'completed': 8, 'accuracy_pct': 80.0},
          'formation': {'label': '4-4-2'},
        },
        'team_1': {
          'possession_pct': 22.9,
          'total_distance_m': 900.5,
          'sprints': 3,
          'passes': {'attempted': 2, 'completed': 0},
        },
      },
      'space_control_pct': {'team_0': 58.0, 'team_1': 42.0},
      'players': [
        {'id': 24, 'team': 0, 'class': 'player', 'visible_s': 30.0, 'distance_m': 103.1, 'top_speed_kmh': 22.0},
        {'id': 44, 'team': 1, 'class': 'player', 'visible_s': 12.0, 'distance_m': 80.0, 'top_speed_kmh': 25.5},
        {'id': 7, 'team': 0, 'class': 'player', 'visible_s': 1.0, 'distance_m': 500.0, 'top_speed_kmh': 39.0},
        {'id': 3, 'team': -2, 'class': 'referee', 'visible_s': 30.0, 'distance_m': 300.0},
        {'id': 9, 'team': 0, 'class': 'goalkeeper', 'visible_s': 30.0, 'distance_m': null, 'speed_curve_kmh': [1.0, null, 3.5]},
      ],
    };

void main() {
  group('MatchStats', () {
    final s = MatchStats.fromJson(_stats());

    test('reads teams, passes and space control', () {
      expect(s.durationS, 30);
      expect(s.teams[0].possession, 77.1);
      expect(s.teams[0].passes.completed, 8);
      expect(s.teams[1].passes.accuracy, isNull);
      expect(s.teams[0].formation, '4-4-2');
      expect(s.teams[1].spaceControl, 42.0);
    });

    test('main players: both teams, seen long enough, most distance first', () {
      final ids = s.mainPlayers.map((p) => p.id).toList();
      expect(ids, [24, 44, 9]); // 7 seen 1 s only, 3 is the referee
      expect(s.topRunner!.id, 24);
      expect(s.fastest!.id, 44); // the 39 km/h glitch of player 7 is not trusted
    });

    test('keeper and speed curve with gaps', () {
      final gk = s.player(9)!;
      expect(gk.isGoalkeeper, isTrue);
      expect(gk.speedCurve, [1.0, null, 3.5]);
      expect(s.player(999), isNull);
    });
  });

  group('Job', () {
    test('team names, status and outputs from the API json', () {
      final j = Job.fromJson({
        'id': 'abc',
        'filename': 'm.mp4',
        'status': 'running',
        'stage': 'detect',
        'progress': 0.4,
        'created_at': 1797456327.0,
        'updated_at': 1797456327.0,
        'options': {'pitch': 'five_a_side', 'team_names': ['الصقور', '']},
        'outputs': ['annotated_web.mp4'],
      });
      expect(j.isActive, isTrue);
      expect(j.has('annotated_web.mp4'), isTrue);
      expect(j.teamNames, ['الصقور', '']);
      final ar = AppLocalizationsAr();
      expect(teamName(ar, j, 0), 'الصقور');
      expect(teamName(ar, j, 1), ar.teamB); // empty name falls back
      expect(pitchLabel(ar, j.pitch), ar.pitchFive);
    });
  });

  group('format', () {
    test('Western digits and units', () {
      expect(n0(1234.4), '1,234');
      expect(n1(7.25), '7.3');
      expect(pct(77.1), '77%');
      expect(n0(null), '–');
      final en = AppLocalizationsEn();
      expect(distance(en, 111.3), ('111', en.meters));
      expect(distance(en, 1043), ('1.0', en.km));
      expect(clock(75), '1:15');
    });
  });
}
