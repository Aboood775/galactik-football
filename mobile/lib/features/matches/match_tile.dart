import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/theme/tokens.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/common.dart';
import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';

/// One match row: date block, title, pitch type, status badge.
class MatchTile extends StatelessWidget {
  const MatchTile({super.key, required this.job});
  final Job job;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    final locale = Localizations.localeOf(context).languageCode;
    final (label, color, icon) = switch (job.status) {
      JobStatus.done => (l.statusReady, t.brand, Icons.check_circle_rounded),
      JobStatus.failed => (l.statusFailed, t.error, Icons.error_rounded),
      JobStatus.running => (l.statusAnalyzing(n0(job.progress * 100)), t.accent, Icons.autorenew_rounded),
      JobStatus.queued => (l.statusQueued, t.textTertiary, Icons.schedule_rounded),
    };
    final date = shortDate(locale, job.createdAt).split(' ');
    return AppCard(
      padding: const EdgeInsetsDirectional.all(Space.md),
      onTap: () => context.push(job.status == JobStatus.done ? '/match/${job.id}' : '/match/${job.id}/processing'),
      child: Row(
        children: [
          Container(
            width: 52,
            height: 52,
            decoration: BoxDecoration(color: t.surface2, borderRadius: BorderRadius.circular(Radii.md)),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Text(date.first, style: context.text.titleMedium?.copyWith(height: 1.1)),
                if (date.length > 1) Text(date.last, style: context.text.labelSmall),
              ],
            ),
          ),
          const SizedBox(width: Space.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(matchTitle(l, job), maxLines: 1, overflow: TextOverflow.ellipsis, style: context.text.titleSmall),
                const SizedBox(height: 2),
                Text('${pitchLabel(l, job.pitch)} · ${timeAgo(l, job.createdAt)}', style: context.text.bodySmall),
              ],
            ),
          ),
          const SizedBox(width: Space.sm),
          StatusBadge(label: label, color: color, icon: icon),
        ],
      ),
    );
  }
}
