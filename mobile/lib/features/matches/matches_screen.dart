import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/theme/tokens.dart';
import '../../core/widgets/buttons.dart';
import '../../core/widgets/common.dart';
import '../../core/widgets/nav_shell.dart';
import '../../core/widgets/states.dart';
import '../../data/models.dart';
import '../../l10n/gen/app_localizations.dart';
import '../../state/providers.dart';
import 'match_tile.dart';

enum _Filter { all, ready, active }

class MatchesScreen extends ConsumerStatefulWidget {
  const MatchesScreen({super.key});

  @override
  ConsumerState<MatchesScreen> createState() => _MatchesScreenState();
}

class _MatchesScreenState extends ConsumerState<MatchesScreen> {
  _Filter _filter = _Filter.all;

  Future<void> _delete(Job job) async {
    final l = AppLocalizations.of(context);
    final ok = await showModalBottomSheet<bool>(
      context: context,
      backgroundColor: context.tokens.sheet,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(Radii.lg + 8))),
      builder: (c) => _ConfirmSheet(title: l.deleteMatch, body: l.deleteConfirm),
    );
    if (ok != true || !mounted) return;
    try {
      await ref.read(repositoryProvider).delete(job.id);
      ref.invalidate(jobsProvider);
      if (mounted) showAppSnack(context, l.deleted);
    } catch (e) {
      if (mounted) showAppSnack(context, ErrorState.message(l, e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final jobs = ref.watch(jobsProvider);
    return SafeArea(
      bottom: false,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.lg, Space.lg, Space.md),
            child: Text(l.matchesTitle, style: context.text.headlineMedium),
          ),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.lg),
            child: Row(children: [
              AppChip(label: l.seeAll, selected: _filter == _Filter.all, onTap: () => setState(() => _filter = _Filter.all)),
              const SizedBox(width: Space.sm),
              AppChip(label: l.statusReady, selected: _filter == _Filter.ready, onTap: () => setState(() => _filter = _Filter.ready)),
              const SizedBox(width: Space.sm),
              AppChip(label: l.filterActive, selected: _filter == _Filter.active, onTap: () => setState(() => _filter = _Filter.active)),
            ]),
          ),
          const SizedBox(height: Space.md),
          Expanded(
            child: RefreshIndicator(
              color: context.tokens.brand,
              onRefresh: () async {
                ref.invalidate(jobsProvider);
                await ref.read(jobsProvider.future).catchError((_) => <Job>[]);
              },
              child: jobs.when(
                loading: () => ListView(
                  padding: const EdgeInsetsDirectional.symmetric(horizontal: Space.lg),
                  children: [
                    for (var i = 0; i < 5; i++) ...[const Skeleton(height: 76, radius: Radii.lg), const SizedBox(height: Space.md)],
                  ],
                ),
                error: (e, _) => ListView(children: [ErrorState(error: e, onRetry: () => ref.invalidate(jobsProvider))]),
                data: (all) {
                  final list = switch (_filter) {
                    _Filter.all => all,
                    _Filter.ready => all.where((j) => j.status == JobStatus.done).toList(),
                    _Filter.active => all.where((j) => j.isActive).toList(),
                  };
                  if (list.isEmpty) {
                    return ListView(children: [
                      EmptyState(
                        title: l.emptyMatchesTitle,
                        body: l.emptyMatchesBody,
                        action: l.uploadFirst,
                        onAction: () => context.push('/upload'),
                      ),
                    ]);
                  }
                  return ListView.separated(
                    padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, 0, Space.lg, kNavClearance),
                    itemCount: list.length,
                    separatorBuilder: (_, _) => const SizedBox(height: Space.md),
                    itemBuilder: (_, i) => GestureDetector(
                      onLongPress: () => _delete(list[i]),
                      child: MatchTile(job: list[i]),
                    ),
                  );
                },
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _ConfirmSheet extends StatelessWidget {
  const _ConfirmSheet({required this.title, required this.body});
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final t = context.tokens;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsetsDirectional.fromSTEB(Space.xl, Space.md, Space.xl, Space.xl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Center(
              child: Container(
                width: 40,
                height: 4,
                decoration: BoxDecoration(color: t.borderStrong, borderRadius: BorderRadius.circular(Radii.pill)),
              ),
            ),
            const SizedBox(height: Space.xl),
            Text(title, style: context.text.titleLarge),
            const SizedBox(height: Space.sm),
            Text(body, style: context.text.bodyMedium),
            const SizedBox(height: Space.xl),
            Row(children: [
              Expanded(child: SecondaryButton(label: l.cancel, onPressed: () => Navigator.pop(context, false))),
              const SizedBox(width: Space.md),
              Expanded(
                child: DangerButton(
                  label: l.delete,
                  color: t.error,
                  onTap: () => Navigator.pop(context, true),
                ),
              ),
            ]),
          ],
        ),
      ),
    );
  }
}

/// Destructive pill (only used to confirm deleting).
class DangerButton extends StatelessWidget {
  const DangerButton({super.key, required this.label, required this.color, required this.onTap});
  final String label;
  final Color color;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(Radii.pill),
      child: Container(
        height: 48,
        alignment: Alignment.center,
        decoration: BoxDecoration(color: color.withValues(alpha: 0.14), borderRadius: BorderRadius.circular(Radii.pill)),
        child: Text(label, style: context.text.labelLarge?.copyWith(color: color)),
      ),
    );
  }
}
