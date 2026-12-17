import 'package:intl/intl.dart';

import '../data/models.dart';
import '../l10n/gen/app_localizations.dart';

/// Numbers are always Western digits, also in Arabic.
final _n0 = NumberFormat('#,##0', 'en');
final _n1 = NumberFormat('#,##0.0', 'en');

String n0(num? v) => v == null ? '–' : _n0.format(v);
String n1(num? v) => v == null ? '–' : _n1.format(v);
String pct(num? v) => v == null ? '–' : '${_n0.format(v)}%';

/// 3.9 (km) from meters; small distances stay in meters.
String km(num? meters) => meters == null ? '–' : _n1.format(meters / 1000);

/// Value + unit for a distance: meters under 1 km, km above (one player in a short clip
/// often runs ~100 m, which reads badly as "0.1 km").
(String, String) distance(AppLocalizations l, num? meters) {
  if (meters == null) return ('–', l.meters);
  return meters < 1000 ? (_n0.format(meters), l.meters) : (_n1.format(meters / 1000), l.km);
}

String teamName(AppLocalizations l, Job job, int team) {
  final n = team < job.teamNames.length ? job.teamNames[team].trim() : '';
  if (n.isNotEmpty) return n;
  return team == 0 ? l.teamA : l.teamB;
}

String matchTitle(AppLocalizations l, Job job) => l.versus(teamName(l, job, 0), teamName(l, job, 1));

String pitchLabel(AppLocalizations l, String pitch) => pitch == 'five_a_side' ? l.pitchFive : l.pitchFull;

String timeAgo(AppLocalizations l, DateTime t) {
  final d = DateTime.now().difference(t);
  if (d.inMinutes < 1) return l.justNow;
  if (d.inHours < 1) return l.minutesAgo('${d.inMinutes}');
  if (d.inDays < 1) return l.hoursAgo('${d.inHours}');
  return l.daysAgo('${d.inDays}');
}

/// "16 Dec" / "16 ديسمبر" with Western digits.
String shortDate(String locale, DateTime t) => DateFormat('d MMM', locale).format(t).replaceAllMapped(
      RegExp('[٠-٩]'),
      (m) => '${m[0]!.codeUnitAt(0) - 0x0660}',
    );

String clock(double seconds) {
  final s = seconds.round();
  return '${s ~/ 60}:${(s % 60).toString().padLeft(2, '0')}';
}
