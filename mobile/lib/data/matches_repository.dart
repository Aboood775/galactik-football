import 'package:cross_file/cross_file.dart';

import 'api_client.dart';
import 'models.dart';

/// The only place the UI layer's providers get match data from.
class MatchesRepository {
  MatchesRepository(this._api);
  final ApiClient _api;

  String fileUrl(Job job, String path) => _api.fileUrl(job.id, path, job.media);

  /// Sign-in header to send with videos and images loaded by URL.
  Map<String, String> get mediaHeaders => _api.headers;
  Future<bool> ping() => _api.health();
  Future<List<Job>> all() => _api.jobs();
  Future<Job> job(String id) => _api.job(id);
  Future<MatchStats> stats(String id) => _api.stats(id);
  Future<String> report(String id, String lang) => _api.report(id, lang);
  Future<void> delete(String id) => _api.delete(id);

  Future<Job> upload({
    required XFile video,
    required String pitch,
    required String teamA,
    required String teamB,
    void Function(double)? onProgress,
  }) =>
      _api.upload(video: video, pitch: pitch, teamA: teamA, teamB: teamB, onProgress: onProgress);

  /// Polls a job until it is done or failed.
  Stream<Job> watch(String id, {Duration every = const Duration(seconds: 2)}) async* {
    while (true) {
      final j = await _api.job(id);
      yield j;
      if (!j.isActive) return;
      await Future<void>.delayed(every);
    }
  }
}
