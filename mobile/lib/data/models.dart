/// Plain data classes for what the analysis server returns. Parsing is defensive: the
/// server may leave fields out (no homography = no meters), so most numbers are nullable.
library;

enum JobStatus { queued, running, done, failed }

JobStatus _status(String? s) => switch (s) {
      'running' => JobStatus.running,
      'done' => JobStatus.done,
      'failed' => JobStatus.failed,
      _ => JobStatus.queued,
    };

double? _d(Object? v) => v is num ? v.toDouble() : null;
int? _i(Object? v) => v is num ? v.toInt() : null;

class Job {
  const Job({
    required this.id,
    required this.filename,
    required this.status,
    required this.stage,
    required this.progress,
    required this.createdAt,
    required this.updatedAt,
    required this.pitch,
    required this.teamNames,
    required this.outputs,
    this.error,
    this.media = '',
  });

  final String id;
  final String filename;
  final JobStatus status;
  final String stage;
  final double progress;
  final DateTime createdAt;
  final DateTime updatedAt;
  final String pitch;
  final List<String> teamNames;
  final List<String> outputs;
  final String? error;

  /// Signed query that opens this job's files without the sign-in header (browser video/img).
  final String media;

  bool get isActive => status == JobStatus.queued || status == JobStatus.running;
  bool has(String file) => outputs.contains(file);

  factory Job.fromJson(Map<String, dynamic> j) {
    final opts = (j['options'] as Map?)?.cast<String, dynamic>() ?? const {};
    final names = (opts['team_names'] as List?)?.map((e) => '$e').toList() ?? const ['', ''];
    DateTime t(Object? v) => v is num
        ? DateTime.fromMillisecondsSinceEpoch((v * 1000).round())
        : DateTime.tryParse('$v') ?? DateTime.now();
    return Job(
      id: '${j['id']}',
      filename: '${j['filename'] ?? ''}',
      status: _status(j['status'] as String?),
      stage: '${j['stage'] ?? ''}',
      progress: _d(j['progress']) ?? 0,
      createdAt: t(j['created_at']),
      updatedAt: t(j['updated_at']),
      pitch: '${opts['pitch'] ?? 'full'}',
      teamNames: [names.isNotEmpty ? names[0] : '', names.length > 1 ? names[1] : ''],
      outputs: (j['outputs'] as List?)?.map((e) => '$e').toList() ?? const [],
      error: j['error'] as String?,
      media: '${j['media'] ?? ''}',
    );
  }
}

class PassStats {
  const PassStats({this.attempted, this.completed, this.accuracy});
  final int? attempted;
  final int? completed;
  final double? accuracy;

  factory PassStats.fromJson(Map<String, dynamic>? j) => PassStats(
        attempted: _i(j?['attempted']),
        completed: _i(j?['completed']),
        accuracy: _d(j?['accuracy_pct']),
      );
}

class TeamStats {
  const TeamStats({
    this.possession,
    this.distanceM,
    this.sprints,
    this.passes = const PassStats(),
    this.formation,
    this.widthM,
    this.depthM,
    this.spaceControl,
  });

  final double? possession;
  final double? distanceM;
  final int? sprints;
  final PassStats passes;
  final String? formation;
  final double? widthM;
  final double? depthM;
  final double? spaceControl;

  factory TeamStats.fromJson(Map<String, dynamic>? j, double? space) => TeamStats(
        possession: _d(j?['possession_pct']),
        distanceM: _d(j?['total_distance_m']),
        sprints: _i(j?['sprints']),
        passes: PassStats.fromJson((j?['passes'] as Map?)?.cast<String, dynamic>()),
        formation: ((j?['formation'] as Map?)?['label']) as String?,
        widthM: _d((j?['shape_avg'] as Map?)?['width_m']),
        depthM: _d((j?['shape_avg'] as Map?)?['depth_m']),
        spaceControl: space,
      );
}

class PlayerStat {
  const PlayerStat({
    required this.id,
    required this.team,
    required this.role,
    required this.visibleS,
    this.distanceM,
    this.topSpeed,
    this.avgSpeed,
    this.sprints,
    this.touches,
    this.passesAttempted,
    this.passesCompleted,
    this.speedCurve = const [],
  });

  final int id;
  final int team;
  final String role;
  final double visibleS;
  final double? distanceM;
  final double? topSpeed;
  final double? avgSpeed;
  final int? sprints;
  final int? touches;
  final int? passesAttempted;
  final int? passesCompleted;
  final List<double?> speedCurve;

  bool get isGoalkeeper => role == 'goalkeeper';

  factory PlayerStat.fromJson(Map<String, dynamic> j) => PlayerStat(
        id: _i(j['id']) ?? 0,
        team: _i(j['team']) ?? -1,
        role: '${j['class'] ?? 'player'}',
        visibleS: _d(j['visible_s']) ?? 0,
        distanceM: _d(j['distance_m']),
        topSpeed: _d(j['top_speed_kmh']),
        avgSpeed: _d(j['avg_speed_kmh']),
        sprints: _i(j['sprints']),
        touches: _i(j['touches']),
        passesAttempted: _i(j['passes_attempted']),
        passesCompleted: _i(j['passes_completed']),
        speedCurve: (j['speed_curve_kmh'] as List?)?.map(_d).toList() ?? const [],
      );
}

class MatchStats {
  const MatchStats({
    required this.durationS,
    required this.teams,
    required this.players,
    required this.minVisibleS,
  });

  final double durationS;
  final List<TeamStats> teams;
  final List<PlayerStat> players;
  final double minVisibleS;

  /// Players (and keepers) of the two teams that were on screen long enough to trust.
  List<PlayerStat> get mainPlayers => players
      .where((p) => (p.team == 0 || p.team == 1) && p.visibleS >= minVisibleS)
      .toList()
    ..sort((a, b) => (b.distanceM ?? 0).compareTo(a.distanceM ?? 0));

  PlayerStat? get topRunner => mainPlayers.isEmpty ? null : mainPlayers.first;

  PlayerStat? get fastest {
    final list = mainPlayers.where((p) => p.topSpeed != null).toList()
      ..sort((a, b) => b.topSpeed!.compareTo(a.topSpeed!));
    return list.isEmpty ? null : list.first;
  }

  PlayerStat? player(int id) {
    for (final p in players) {
      if (p.id == id) return p;
    }
    return null;
  }

  factory MatchStats.fromJson(Map<String, dynamic> j, {double minVisibleS = 3}) {
    final teams = (j['teams'] as Map?)?.cast<String, dynamic>() ?? const {};
    final space = (j['space_control_pct'] as Map?)?.cast<String, dynamic>() ?? const {};
    final meta = (j['meta'] as Map?)?.cast<String, dynamic>() ?? const {};
    return MatchStats(
      durationS: _d(meta['duration_analyzed_s']) ?? 0,
      teams: [
        TeamStats.fromJson((teams['team_0'] as Map?)?.cast<String, dynamic>(), _d(space['team_0'])),
        TeamStats.fromJson((teams['team_1'] as Map?)?.cast<String, dynamic>(), _d(space['team_1'])),
      ],
      players: ((j['players'] as List?) ?? const [])
          .whereType<Map>()
          .map((e) => PlayerStat.fromJson(e.cast<String, dynamic>()))
          .toList(),
      minVisibleS: minVisibleS,
    );
  }
}
