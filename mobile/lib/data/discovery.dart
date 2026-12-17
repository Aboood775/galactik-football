/// Finds Galactik Football servers on the same Wi-Fi (UDP broadcast). Not available on
/// the web, where browsers cannot send UDP: there it returns nothing.
library;

export 'discovery_stub.dart' if (dart.library.io) 'discovery_io.dart';
