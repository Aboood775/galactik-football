import 'dart:convert';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:http/http.dart' as http;
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:supabase_flutter/supabase_flutter.dart';

import 'app.dart';
import 'data/auth_repository.dart';
import 'state/providers.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final prefs = await SharedPreferences.getInstance();
  if (kIsWeb) {
    try {
      final r = await http
          .get(Uri.base.resolve('server.json?t=${DateTime.now().millisecondsSinceEpoch}'))
          .timeout(const Duration(seconds: 5));
      final url = (jsonDecode(r.body) as Map)['api_url'];
      if (r.statusCode == 200 && url is String && url.isNotEmpty) hostedServerUrl = url;
    } catch (_) {} // no server.json (local run): keep the default
  }
  if (kAuthConfigured) {
    await Supabase.initialize(url: kSupabaseUrl, publishableKey: kSupabaseKey);
  }
  // Fonts download once and are cached; the first frame falls back to the system font.
  GoogleFonts.config.allowRuntimeFetching = true;
  runApp(ProviderScope(
    overrides: [prefsProvider.overrideWithValue(prefs)],
    child: const GalactikApp(),
  ));
}
