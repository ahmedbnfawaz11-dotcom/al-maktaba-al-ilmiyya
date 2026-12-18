import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('catalog contains 33 uniquely identified book entries', () async {
    final raw = await rootBundle.loadString('assets/catalog.json');
    final entries = (jsonDecode(raw) as List).cast<Map<String, dynamic>>();
    expect(entries.length, 33);
    final ids = entries.map((entry) => entry['id']).toSet();
    expect(ids.length, entries.length);
    expect(entries.every((entry) => (entry['title'] as String).isNotEmpty), isTrue);
  });
}
