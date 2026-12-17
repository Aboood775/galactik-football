import 'dart:ui';

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../l10n/gen/app_localizations.dart';
import '../theme/tokens.dart';
import 'backdrop.dart';
import 'pressable.dart';

/// Space screens leave at the bottom so nothing hides under the floating nav.
const double kNavClearance = 112;

/// Tabs with a floating, blurred bottom bar and a raised centre button for the main
/// action (upload a match). The bar slides away while the keyboard is open.
class NavShell extends StatelessWidget {
  const NavShell({super.key, required this.shell});
  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final keyboard = MediaQuery.viewInsetsOf(context).bottom > 0;
    return Scaffold(
      resizeToAvoidBottomInset: true,
      body: Backdrop(
        child: Stack(
          children: [
            Positioned.fill(child: shell),
            AnimatedPositionedDirectional(
              duration: Motion.normal,
              curve: Motion.curve,
              start: Space.lg,
              end: Space.lg,
              bottom: keyboard ? -120 : MediaQuery.paddingOf(context).bottom + Space.md,
              child: _Bar(
                index: shell.currentIndex,
                onTab: (i) => shell.goBranch(i, initialLocation: i == shell.currentIndex),
                onUpload: () => context.push('/upload'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Bar extends StatelessWidget {
  const _Bar({required this.index, required this.onTab, required this.onUpload});

  final int index;
  final ValueChanged<int> onTab;
  final VoidCallback onUpload;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final l = AppLocalizations.of(context);
    final items = [
      (Icons.home_rounded, Icons.home_outlined, l.navHome),
      (Icons.sports_soccer_rounded, Icons.sports_soccer_outlined, l.navMatches),
      (Icons.insights_rounded, Icons.insights_outlined, l.navStats),
      (Icons.person_rounded, Icons.person_outline_rounded, l.navAccount),
    ];
    Widget tab(int i) => Expanded(
          child: _Tab(
            icon: index == i ? items[i].$1 : items[i].$2,
            label: items[i].$3,
            selected: index == i,
            onTap: () => onTab(i),
          ),
        );
    return SizedBox(
      height: 76,
      child: Stack(
        clipBehavior: Clip.none,
        alignment: Alignment.bottomCenter,
        children: [
          ClipRRect(
            borderRadius: BorderRadius.circular(26),
            child: BackdropFilter(
              filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
              child: Container(
                height: 68,
                decoration: BoxDecoration(
                  color: t.nav,
                  borderRadius: BorderRadius.circular(26),
                  border: Border.all(color: t.borderStrong),
                ),
                child: Row(children: [tab(0), tab(1), const SizedBox(width: 72), tab(2), tab(3)]),
              ),
            ),
          ),
          Positioned(
            top: -14,
            child: Semantics(
              button: true,
              label: l.navUpload,
              child: Pressable(
                onTap: onUpload,
                scale: 0.92,
                child: Container(
                  width: 60,
                  height: 60,
                  decoration: BoxDecoration(
                    color: t.brand,
                    shape: BoxShape.circle,
                    border: Border.all(color: t.background, width: 4),
                    boxShadow: [BoxShadow(color: t.brand.withValues(alpha: 0.4), blurRadius: 20, offset: const Offset(0, 8))],
                  ),
                  child: Icon(Icons.add_rounded, color: t.onBrand, size: 30),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Tab extends StatelessWidget {
  const _Tab({required this.icon, required this.label, required this.selected, required this.onTap});

  final IconData icon;
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    final c = selected ? t.brand : t.textTertiary;
    return Pressable(
      onTap: onTap,
      semanticLabel: label,
      child: SizedBox(
        height: 68,
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            AnimatedSwitcher(duration: Motion.fast, child: Icon(icon, key: ValueKey(icon), color: c, size: 24)),
            const SizedBox(height: 3),
            Text(label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: context.text.labelSmall?.copyWith(color: c, fontWeight: selected ? FontWeight.w600 : FontWeight.w500)),
          ],
        ),
      ),
    );
  }
}

/// Header row for detail pages: back button, title, optional trailing widget.
class PageHeader extends StatelessWidget {
  const PageHeader({super.key, required this.title, this.subtitle, this.trailing, this.onBack});

  final String title;
  final String? subtitle;
  final Widget? trailing;
  final VoidCallback? onBack;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.sm, Space.lg, Space.sm),
      child: Row(
        children: [
          if (onBack != null) ...[
            _Back(onBack: onBack!),
            const SizedBox(width: Space.md),
          ],
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, maxLines: 1, overflow: TextOverflow.ellipsis, style: context.text.titleLarge),
                if (subtitle != null)
                  Text(subtitle!, maxLines: 1, overflow: TextOverflow.ellipsis, style: context.text.bodySmall),
              ],
            ),
          ),
          ?trailing,
        ],
      ),
    );
  }
}

class _Back extends StatelessWidget {
  const _Back({required this.onBack});
  final VoidCallback onBack;

  @override
  Widget build(BuildContext context) {
    final t = context.tokens;
    return Pressable(
      onTap: onBack,
      scale: 0.92,
      semanticLabel: MaterialLocalizations.of(context).backButtonTooltip,
      child: Container(
        width: kTouchTarget,
        height: kTouchTarget,
        decoration: BoxDecoration(shape: BoxShape.circle, color: t.surface2, border: Border.all(color: t.border)),
        child: Icon(Icons.arrow_back_rounded, size: 20, color: t.text),
      ),
    );
  }
}

/// Detail page frame: backdrop, safe area, header, scrollable body.
class DetailScaffold extends StatelessWidget {
  const DetailScaffold({super.key, required this.header, required this.body, this.bottom});

  final Widget header;
  final Widget body;
  final Widget? bottom;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Backdrop(
        child: SafeArea(
          child: Column(
            children: [
              header,
              Expanded(child: body),
              if (bottom != null)
                Padding(
                  padding: const EdgeInsetsDirectional.fromSTEB(Space.lg, Space.sm, Space.lg, Space.lg),
                  child: bottom,
                ),
            ],
          ),
        ),
      ),
    );
  }
}
