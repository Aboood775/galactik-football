import 'dart:async';
import 'dart:convert';

import 'package:cross_file/cross_file.dart';
import 'package:http/http.dart' as http;

import 'models.dart';

/// Why a request failed, in terms the UI can explain to a person.
enum ApiErrorKind { network, server, tooBig, badVideo, notReady, notFound, unauthorized }

class ApiException implements Exception {
  const ApiException(this.kind, [this.detail]);
  final ApiErrorKind kind;
  final String? detail;

  @override
  String toString() => 'ApiException($kind, $detail)';
}

/// Talks to the Galactik Football FastAPI server (`python cli.py serve`).
class ApiClient {
  ApiClient(String baseUrl, {http.Client? client, this.token})
      : base = baseUrl.endsWith('/') ? baseUrl.substring(0, baseUrl.length - 1) : baseUrl,
        _http = client ?? http.Client();

  final String base;
  final http.Client _http;

  /// Current sign-in token (null = not signed in / sign-in not configured).
  final String? Function()? token;

  /// Headers for every request, also for videos and images loaded by URL.
  Map<String, String> get headers {
    final t = token?.call();
    return t == null ? const {} : {'Authorization': 'Bearer $t'};
  }
  static const _timeout = Duration(seconds: 20);

  Uri _u(String path) => Uri.parse('$base$path');

  /// Public URL of an output file (video, heatmap) for players and Image.network.
  String fileUrl(String jobId, String path, [String media = '']) =>
      '$base/api/jobs/$jobId/files/$path${media.isEmpty ? '' : '?$media'}';

  Future<http.Response> _get(String path, {Duration timeout = _timeout}) async {
    try {
      final r = await _http.get(_u(path), headers: headers).timeout(timeout);
      _check(r.statusCode, r.body);
      return r;
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(ApiErrorKind.network);
    }
  }

  void _check(int code, String body) {
    if (code < 300) return;
    throw ApiException(
      switch (code) {
        401 => ApiErrorKind.unauthorized,
        404 => ApiErrorKind.notFound,
        409 => ApiErrorKind.notReady,
        413 => ApiErrorKind.tooBig,
        400 => ApiErrorKind.badVideo,
        _ => ApiErrorKind.server,
      },
      body,
    );
  }

  Future<bool> health() async {
    try {
      // short: a laptop that is not there should not hold the splash screen
      await _get('/api/health', timeout: const Duration(seconds: 3));
      return true;
    } catch (_) {
      return false;
    }
  }

  Future<List<Job>> jobs() async {
    final r = await _get('/api/jobs');
    final list = (jsonDecode(r.body) as List).whereType<Map>();
    final jobs = list.map((e) => Job.fromJson(e.cast<String, dynamic>())).toList()
      ..sort((a, b) => b.createdAt.compareTo(a.createdAt));
    return jobs;
  }

  Future<Job> job(String id) async {
    final r = await _get('/api/jobs/$id');
    return Job.fromJson((jsonDecode(r.body) as Map).cast<String, dynamic>());
  }

  Future<MatchStats> stats(String id) async {
    final r = await _get('/api/jobs/$id/stats');
    return MatchStats.fromJson((jsonDecode(utf8.decode(r.bodyBytes)) as Map).cast<String, dynamic>());
  }

  Future<String> report(String id, String lang) async {
    final r = await _get('/api/jobs/$id/report/$lang');
    return utf8.decode(r.bodyBytes);
  }

  Future<void> delete(String id) async {
    try {
      final r = await _http.delete(_u('/api/jobs/$id'), headers: headers).timeout(_timeout);
      _check(r.statusCode, r.body);
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(ApiErrorKind.network);
    }
  }

  /// Uploads the video as a stream (no full copy in memory on Android) and reports
  /// progress 0..1 while the bytes go out.
  Future<Job> upload({
    required XFile video,
    required String pitch,
    required String teamA,
    required String teamB,
    void Function(double progress)? onProgress,
  }) async {
    try {
      final length = await video.length();
      var sent = 0;
      final stream = video.openRead().transform<List<int>>(
        StreamTransformer.fromHandlers(handleData: (chunk, sink) {
          sent += chunk.length;
          if (length > 0) onProgress?.call(sent / length);
          sink.add(chunk);
        }),
      );
      final req = http.MultipartRequest('POST', _u('/api/jobs'))
        ..headers.addAll(headers)
        ..fields['pitch'] = pitch
        ..fields['team_a'] = teamA
        ..fields['team_b'] = teamB
        ..files.add(http.MultipartFile('video', stream, length, filename: video.name));
      final res = await _http.send(req);
      final body = await res.stream.bytesToString();
      _check(res.statusCode, body);
      return Job.fromJson((jsonDecode(body) as Map).cast<String, dynamic>());
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException(ApiErrorKind.network);
    }
  }
}
