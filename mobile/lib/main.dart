import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final library = await LibraryStore.open();
  runApp(LibraryApp(store: library));
}

class Book {
  final String id, title, category, description;
  final String text;
  final bool favorite;
  const Book({required this.id, required this.title, required this.category,
    required this.description, this.text = '', this.favorite = false});
  factory Book.fromMap(Map<String, Object?> m) => Book(
    id: m['id'] as String, title: m['title'] as String,
    category: m['category'] as String, description: m['description'] as String,
    text: (m['text'] as String?) ?? '', favorite: (m['favorite'] as int? ?? 0) == 1);
  Map<String, Object?> toMap() => {'id':id,'title':title,'category':category,
    'description':description,'text':text,'favorite':favorite ? 1 : 0};
}

class LibraryStore {
  late final Database db;
  LibraryStore._();
  static Future<LibraryStore> open() async {
    final store = LibraryStore._();
    final dir = await getDatabasesPath();
    store.db = await openDatabase(p.join(dir, 'al_maktaba.db'), version: 1,
      onCreate: (db, version) async {
        await db.execute('''CREATE TABLE books(
          id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
          description TEXT NOT NULL, text TEXT NOT NULL DEFAULT '',
          favorite INTEGER NOT NULL DEFAULT 0)''');
      });
    final count = Sqflite.firstIntValue(await store.db.rawQuery('SELECT COUNT(*) FROM books')) ?? 0;
    if (count == 0) {
      final raw = await rootBundle.loadString('assets/catalog.json');
      final items = (jsonDecode(raw) as List).cast<Map<String, dynamic>>();
      final batch = store.db.batch();
      for (final item in items) {
        batch.insert('books', {...item, 'text':'', 'favorite':0},
          conflictAlgorithm: ConflictAlgorithm.ignore);
      }
      await batch.commit(noResult: true);
    }
    // Import bundled texts into SQLite on first launch; keep user favorites intact.
    const bundledTexts = <String>['th2', 'th3', 'th5', 'th12'];
    for (final id in bundledTexts) {
      final existing = await store.db.query('books', columns: ['text'],
        where: 'id = ?', whereArgs: [id], limit: 1);
      if (existing.isEmpty || (existing.first['text'] as String? ?? '').isNotEmpty) {
        continue;
      }
      try {
        final text = await rootBundle.loadString('assets/books/$id.md');
        await store.db.update('books', {'text': text}, where: 'id = ?', whereArgs: [id]);
      } on FlutterError {
        // A missing optional text must never prevent the library from opening.
      }
    }
    return store;
  }
  Future<List<Book>> all({String query = '', String category = 'الكل', bool favorites = false}) async {
    final where = <String>[], args = <Object?>[];
    if (query.trim().isNotEmpty) { where.add('(title LIKE ? OR description LIKE ? OR text LIKE ?)'); args.addAll(['%$query%','%$query%','%$query%']); }
    if (category != 'الكل') { where.add('category = ?'); args.add(category); }
    if (favorites) where.add('favorite = 1');
    final rows = await db.query('books', where: where.isEmpty ? null : where.join(' AND '),
      whereArgs: args, orderBy: 'title COLLATE NOCASE');
    return rows.map(Book.fromMap).toList();
  }
  Future<void> toggleFavorite(Book b) async => db.update('books',
    {'favorite': b.favorite ? 0 : 1}, where: 'id = ?', whereArgs: [b.id]);
}

class LibraryApp extends StatelessWidget {
  final LibraryStore store;
  const LibraryApp({super.key, required this.store});
  @override Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false, title: 'المكتبة العلمية',
    theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff0d5b46)),
      scaffoldBackgroundColor: const Color(0xfff7f4eb), useMaterial3: true,
      appBarTheme: const AppBarTheme(backgroundColor: Color(0xff083d32), foregroundColor: Colors.white)),
    home: HomePage(store: store));
}

class HomePage extends StatefulWidget {
  final LibraryStore store;
  const HomePage({super.key, required this.store});
  @override State<HomePage> createState() => _HomePageState();
}
class _HomePageState extends State<HomePage> {
  String query = '', category = 'الكل';
  bool onlyFavorites = false;
  final tts = FlutterTts();
  @override void dispose() { tts.stop(); super.dispose(); }
  @override Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('المكتبة العلمية'), centerTitle: true,
      actions: [
        IconButton(tooltip:'ترجمة المؤلف', icon: const Icon(Icons.person_outline), onPressed: () {
          Navigator.push(context, MaterialPageRoute(builder: (_) => const BiographyPage()));
        }),
        IconButton(tooltip:'المفضلة', onPressed:(){setState(()=>onlyFavorites=!onlyFavorites);},
          icon: Icon(onlyFavorites ? Icons.favorite : Icons.favorite_border))]),
    body: Column(children: [
      Padding(padding: const EdgeInsets.all(12), child: TextField(
        textDirection: TextDirection.rtl, decoration: const InputDecoration(
          hintText:'ابحث عن كتاب...', prefixIcon:Icon(Icons.search), border:OutlineInputBorder()),
        onChanged:(v)=>setState(()=>query=v))),
      SizedBox(height:48, child: ListView(scrollDirection:Axis.horizontal, children:
        ['الكل','العقيدة','الفقه','الحديث','السيرة والآداب'].map((c)=>Padding(
          padding: const EdgeInsets.symmetric(horizontal:4),
          child: ChoiceChip(label:Text(c), selected:category==c,
            onSelected:(_)=>setState(()=>category=c)))).toList())),
      Expanded(child: FutureBuilder<List<Book>>(future:widget.store.all(
        query:query, category:category, favorites:onlyFavorites), builder:(context,snapshot){
        if(!snapshot.hasData) return const Center(child:CircularProgressIndicator());
        final books=snapshot.data!;
        if(books.isEmpty) return const Center(child:Text('لا توجد نتائج'));
        return ListView.builder(itemCount:books.length, itemBuilder:(context,i){
          final b=books[i];
          return Card(margin:const EdgeInsets.symmetric(horizontal:12,vertical:5), child:ListTile(
            title:Text(b.title,textDirection:TextDirection.rtl,style:const TextStyle(fontWeight:FontWeight.bold)),
            subtitle:Text(b.category+' • '+b.description,maxLines:2,overflow:TextOverflow.ellipsis,textDirection:TextDirection.rtl),
            trailing:const Icon(Icons.chevron_left), onTap:() async {
              await Navigator.push(context,MaterialPageRoute(builder:(_)=>ReaderPage(book:b,store:widget.store,tts:tts)));
              setState((){});
            }));
        });
      })),
    ]),
    bottomNavigationBar: const Padding(padding:EdgeInsets.all(10),
      child:Text('نسخة Android تجريبية قيد البناء • تُضاف النصوص بعد توثيقها',textAlign:TextAlign.center,style:TextStyle(fontSize:11))),
  );
}

class ReaderPage extends StatefulWidget {
  final Book book; final LibraryStore store; final FlutterTts tts;
  const ReaderPage({super.key,required this.book,required this.store,required this.tts});
  @override State<ReaderPage> createState()=>_ReaderPageState();
}
class _ReaderPageState extends State<ReaderPage> {
  late bool favorite;
  String explanation = '';
  bool showExplanation = false;
  @override void initState(){super.initState();favorite=widget.book.favorite;widget.tts.setLanguage('ar');_loadExplanation();}
  Future<void> _loadExplanation() async {
    try {
      final value = await rootBundle.loadString('assets/explanations/${widget.book.id}.md');
      if (mounted) setState(() => explanation = value);
    } on FlutterError {
      // No guide is bundled for this title yet.
    }
  }
  @override Widget build(BuildContext context)=>Scaffold(
    appBar:AppBar(title:Text(widget.book.title, maxLines:1,overflow:TextOverflow.ellipsis),
      actions:[IconButton(tooltip: 'معلومات الكتاب', icon: const Icon(Icons.info_outline), onPressed: () {
        showDialog<void>(context: context, builder: (context) => AlertDialog(
          title: Text(widget.book.title, textDirection: TextDirection.rtl),
          content: Text(
            '${widget.book.category}\\n\\n${widget.book.description}\\n\\nتنبيه: لا يُعرض في هذه النسخة إلا النص المضمّن والمتحقق من وجوده. ويجب مراجعة نسبة كل رسالة أو مختصر إلى مصدره قبل اعتمادها.',
            textDirection: TextDirection.rtl,
          ),
          actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('إغلاق'))],
        ));
      }), IconButton(icon:Icon(favorite?Icons.favorite:Icons.favorite_border),onPressed:()async{
        await widget.store.toggleFavorite(widget.book);setState(()=>favorite=!favorite);
      })]),
    body:Padding(padding:const EdgeInsets.all(18),child:Column(children:[
      Text(widget.book.category,style:TextStyle(color:Theme.of(context).colorScheme.primary)),
      const SizedBox(height:12),
      ToggleButtons(
        isSelected: [!showExplanation, showExplanation],
        onPressed: (index) => setState(() => showExplanation = index == 1),
        borderRadius: BorderRadius.circular(10),
        children: const [
          Padding(padding: EdgeInsets.symmetric(horizontal: 22, vertical: 9), child: Text('المتن')),
          Padding(padding: EdgeInsets.symmetric(horizontal: 22, vertical: 9), child: Text('الشرح')),
        ],
      ),
      const SizedBox(height: 10),
      Expanded(child:SingleChildScrollView(child:SelectableText(
        showExplanation
          ? (explanation.isEmpty
              ? 'لا يتوفر شرح مستقل لهذا العنوان في هذه النسخة بعد.'
              : explanation)
          : (widget.book.text.isEmpty
              ? 'لم يُدرج متن هذا الكتاب في حزمة Android بعد. لن نعرض نصًا غير موثق أو ننشئ متنًا بديلًا.\\n\\nيمكن قراءة النسخة الرقمية من موقع المكتبة عند توفر الاتصال.'
              : widget.book.text),
        textDirection:TextDirection.rtl,style:const TextStyle(fontSize:19,height:2)))),
      Row(mainAxisAlignment:MainAxisAlignment.center,children:[
        IconButton(tooltip:'قراءة صوتية آلية',icon:const Icon(Icons.volume_up),onPressed:()=>widget.tts.speak(widget.book.text.isEmpty?widget.book.title:widget.book.text)),
        IconButton(tooltip:'إيقاف الصوت',icon:const Icon(Icons.stop),onPressed:()=>widget.tts.stop()),
      ]),
      const Text('الصوت في هذه النسخة آلي من محرك الجهاز، وليس تسجيلًا بشريًا.',style:TextStyle(fontSize:11),textAlign:TextAlign.center),
    ])));
}


class BiographyPage extends StatelessWidget {
  const BiographyPage({super.key});
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('ترجمة الإمام المؤلف')),
    body: FutureBuilder<String>(
      future: rootBundle.loadString('assets/biography.md'),
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snapshot.hasError || !snapshot.hasData) {
          return const Center(child: Text('تعذر تحميل الترجمة.'));
        }
        return SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: SelectableText(snapshot.data!,
            textDirection: TextDirection.rtl,
            style: const TextStyle(fontSize: 17, height: 2)),
        );
      },
    ),
  );
}
