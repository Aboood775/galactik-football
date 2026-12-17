import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'discovery_types.dart';

export 'discovery_types.dart';

const bool kCanDiscover = true;

/// Broadcasts the magic word and collects every answer for [wait].
Future<List<FoundServer>> discoverServers({Duration wait = const Duration(seconds: 2)}) async {
  final found = <String, FoundServer>{};
  RawDatagramSocket? socket;
  try {
    socket = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 0);
    socket.broadcastEnabled = true;
    final done = Completer<void>();
    final sub = socket.listen((event) {
      if (event != RawSocketEvent.read) return;
      final d = socket!.receive();
      if (d == null) return;
      try {
        final info = jsonDecode(utf8.decode(d.data)) as Map<String, dynamic>;
        if (info['service'] != 'galactik-football') return;
        final url = 'http://${d.address.address}:${info['port'] ?? 8000}';
        found[url] = FoundServer(name: '${info['name'] ?? d.address.address}', url: url);
      } catch (_) {
        // not one of ours
      }
    });
    final msg = utf8.encode(kDiscoveryMagic);
    // send a few times: the first packet is sometimes dropped while Wi-Fi wakes up
    for (var i = 0; i < 3; i++) {
      socket.send(msg, InternetAddress('255.255.255.255'), kDiscoveryPort);
      await Future<void>.delayed(const Duration(milliseconds: 150));
    }
    Timer(wait, () {
      if (!done.isCompleted) done.complete();
    });
    await done.future;
    await sub.cancel();
  } catch (_) {
    // no network / permission: nothing found
  } finally {
    socket?.close();
  }
  return found.values.toList();
}
