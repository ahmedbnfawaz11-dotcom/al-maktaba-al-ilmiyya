import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('four bundled Arabic book texts are present for offline reading', () async {
    for (final id in ['th2', 'th3', 'th5', 'th12']) {
      final text = await rootBundle.loadString('assets/books/$id.md');
      expect(text.length, greaterThan(1000), reason: '$id must contain a substantial text');
      expect(text, contains('المصدر'));
    }
  });
}
