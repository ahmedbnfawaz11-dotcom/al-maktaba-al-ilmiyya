import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('author biography is bundled with its references', () async {
    final biography = await rootBundle.loadString('assets/biography.md');
    expect(biography, contains('المصادر'));
    expect(biography, contains('1115هـ'));
    expect(biography, contains('1206هـ'));
    expect(biography, contains('journals.imamu.edu.sa'));
  });

  test('five library-prepared study guides are bundled separately', () async {
    for (final id in ['th1', 'th7', 'fi2', 'si1', 'aq1']) {
      final guide = await rootBundle.loadString('assets/explanations/$id.md');
      expect(guide.length, greaterThan(500), reason: '$id guide should not be empty');
      expect(guide, contains('من إعداد المكتبة'));
    }
  });
}
