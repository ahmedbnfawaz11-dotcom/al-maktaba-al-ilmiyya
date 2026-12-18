import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

const forest = Color(0xff073b2d), emerald = Color(0xff0d6048), gold = Color(0xffc9a34a), paper = Color(0xfff5efdf);

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final store = await LibraryStore.open();
  final prefs = await SharedPreferences.getInstance();
  runApp(LibraryApp(store: store, firstLaunch: !(prefs.getBool('intro_seen') ?? false)));
}
class Book {
  final String id, title, category, description, text;
  final bool favorite;
  const Book({required this.id, required this.title, required this.category, required this.description, this.text = '', this.favorite = false});
  factory Book.fromMap(Map<String, Object?> m) => Book(id:m['id'] as String,title:m['title'] as String,category:m['category'] as String,description:m['description'] as String,text:(m['text'] as String?)??'',favorite:(m['favorite'] as int? ?? 0)==1);
}
class LibraryStore {
  late final Database db;
  LibraryStore._();
  static Future<LibraryStore> open() async {
    final s=LibraryStore._(); final dir=await getDatabasesPath();
    s.db=await openDatabase(p.join(dir,'al_maktaba.db'),version:1,onCreate:(db,v) async {await db.execute('''CREATE TABLE books(id TEXT PRIMARY KEY,title TEXT NOT NULL,category TEXT NOT NULL,description TEXT NOT NULL,text TEXT NOT NULL DEFAULT '',favorite INTEGER NOT NULL DEFAULT 0)''');});
    // Seed missing catalog entries on every launch. ignore preserves existing
    // reader text and favorites while allowing newly added books to appear.
    final raw=await rootBundle.loadString('assets/catalog.json');
    final items=(jsonDecode(raw) as List).cast<Map<String,dynamic>>();
    final batch=s.db.batch();
    for(final item in items){batch.insert('books',{...item,'text':'','favorite':0},conflictAlgorithm:ConflictAlgorithm.ignore);}
    await batch.commit(noResult:true);
    // Load every locally bundled book by catalog ID, not a hand-maintained list.
    // Existing non-empty text is preserved; newly added Markdown files are picked up automatically.
    for(final item in items){
      final id=item['id'] as String;
      final rows=await s.db.query('books',columns:['text'],where:'id=?',whereArgs:[id],limit:1);
      if(rows.isEmpty||(rows.first['text'] as String? ?? '').trim().isNotEmpty)continue;
      try{final txt=await rootBundle.loadString('assets/books/$id.md');
        if(txt.trim().isNotEmpty)await s.db.update('books',{'text':txt},where:'id=?',whereArgs:[id]);
      }on FlutterError{}
    }
    return s;
  }
  Future<List<Book>> all({String query='',String category='الكل',bool favorites=false}) async {final w=<String>[],a=<Object?>[];if(query.trim().isNotEmpty){w.add('(title LIKE ? OR description LIKE ? OR text LIKE ?)');a.addAll(['%$query%','%$query%','%$query%']);}if(category!='الكل'){w.add('category=?');a.add(category);}if(favorites)w.add('favorite=1');final rows=await db.query('books',where:w.isEmpty?null:w.join(' AND '),whereArgs:a,orderBy:'title COLLATE NOCASE');return rows.map(Book.fromMap).toList();}
  Future<void> toggleFavorite(Book b)=>db.update('books',{'favorite':b.favorite?0:1},where:'id=?',whereArgs:[b.id]);
}
class LibraryApp extends StatelessWidget {
  final LibraryStore store; final bool firstLaunch;
  const LibraryApp({super.key,required this.store,required this.firstLaunch});
  @override Widget build(BuildContext context)=>MaterialApp(debugShowCheckedModeBanner:false,title:'المكتبة العلمية',theme:ThemeData(useMaterial3:true,scaffoldBackgroundColor:paper,colorScheme:ColorScheme.fromSeed(seedColor:emerald)),home:firstLaunch?WelcomePage(store:store):HomePage(store:store));
}
class WelcomePage extends StatelessWidget {
  final LibraryStore store; const WelcomePage({super.key,required this.store});
  Future<void> _continue(BuildContext context) async {final p=await SharedPreferences.getInstance();await p.setBool('intro_seen',true);if(context.mounted)Navigator.pushReplacement(context,MaterialPageRoute(builder:(_)=>TitlePage(store:store)));}
  @override Widget build(BuildContext context)=>Scaffold(backgroundColor:forest,body:SafeArea(child:Center(child:SingleChildScrollView(padding:const EdgeInsets.all(26),child:Column(mainAxisAlignment:MainAxisAlignment.center,children:[
    const Icon(Icons.auto_stories_rounded,color:gold,size:72),const SizedBox(height:24),
    const Text('الحمد لله رب العالمين',textDirection:TextDirection.rtl,style:TextStyle(color:gold,fontSize:27,fontWeight:FontWeight.bold)),
    const SizedBox(height:18),const Text('والصلاة والسلام على نبينا محمد، وعلى آله وصحبه أجمعين',textDirection:TextDirection.rtl,textAlign:TextAlign.center,style:TextStyle(color:Colors.white,fontSize:20,height:1.9)),
    const SizedBox(height:26),const Text('اللهم اجعل هذا العمل خالصًا لوجهك الكريم، وانفع به قارئه وناشره، واغفر لصاحب هذا العمل ومصممه، واجزه خير الجزاء.',textDirection:TextDirection.rtl,textAlign:TextAlign.center,style:TextStyle(color:Color(0xffffedc2),fontSize:18,height:2)),
    const SizedBox(height:36),OutlinedButton.icon(onPressed:()=>_continue(context),icon:const Icon(Icons.arrow_back,color:gold),label:const Text('المتابعة',style:TextStyle(color:gold,fontSize:18)),style:OutlinedButton.styleFrom(side:const BorderSide(color:gold),padding:const EdgeInsets.symmetric(horizontal:36,vertical:15)))
  ])))));
}
class TitlePage extends StatelessWidget {
  final LibraryStore store; const TitlePage({super.key,required this.store});
  @override Widget build(BuildContext context)=>Scaffold(backgroundColor:forest,body:SafeArea(child:Center(child:Padding(padding:const EdgeInsets.all(24),child:Column(mainAxisAlignment:MainAxisAlignment.center,children:[
    Container(padding:const EdgeInsets.all(24),decoration:BoxDecoration(border:Border.all(color:gold,width:2),borderRadius:BorderRadius.circular(28),gradient:const LinearGradient(colors:[Color(0xff0a4a38),forest])),child:Column(children:[const Icon(Icons.menu_book_rounded,color:gold,size:78),const SizedBox(height:24),const Text('المكتبة العلمية',textDirection:TextDirection.rtl,textAlign:TextAlign.center,style:TextStyle(color:gold,fontSize:32,fontWeight:FontWeight.bold)),const SizedBox(height:14),const Text('للإمام العلامة الشيخ محمد بن عبد الوهاب بن سليمان التميمي النجدي الحنبلي',textDirection:TextDirection.rtl,textAlign:TextAlign.center,style:TextStyle(color:Colors.white,fontSize:20,height:1.9)),const SizedBox(height:20),const Divider(color:gold),const Text('علمٌ يُقرأ، وأثرٌ يُنتفع به',style:TextStyle(color:Color(0xffffe7ad),fontSize:15))])),const SizedBox(height:32),FilledButton(onPressed:()=>Navigator.pushReplacement(context,MaterialPageRoute(builder:(_)=>HomePage(store:store))),style:FilledButton.styleFrom(backgroundColor:gold,foregroundColor:forest,padding:const EdgeInsets.symmetric(horizontal:44,vertical:16)),child:const Text('دخول المكتبة',style:TextStyle(fontSize:18,fontWeight:FontWeight.bold)))
  ])))));
}
class HomePage extends StatefulWidget {
  final LibraryStore store;
  const HomePage({super.key, required this.store});
  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  String query = '';
  String category = 'الكل';
  bool favorites = false;

  final categories = <String>['العقيدة', 'الفقه', 'الحديث', 'السيرة والآداب'];
  final icons = <IconData>[
    Icons.account_balance,
    Icons.balance,
    Icons.menu_book,
    Icons.history_edu,
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: forest,
        foregroundColor: gold,
        centerTitle: true,
        title: const Text('المكتبة العلمية'),
        actions: [
          IconButton(
            tooltip: 'ترجمة الإمام',
            icon: const Icon(Icons.person_outline),
            onPressed: () => Navigator.push(
              context,
              MaterialPageRoute(builder: (_) => const BiographyPage()),
            ),
          ),
          IconButton(
            tooltip: 'المفضلة',
            icon: Icon(favorites ? Icons.favorite : Icons.favorite_border),
            onPressed: () => setState(() => favorites = !favorites),
          ),
        ],
      ),
      body: Column(
        children: [
          Container(
            width: double.infinity,
            padding: const EdgeInsets.fromLTRB(18, 20, 18, 22),
            decoration: const BoxDecoration(
              color: forest,
              borderRadius: BorderRadius.vertical(bottom: Radius.circular(26)),
            ),
            child: Column(
              children: [
                const Text(
                  'وَقُلْ رَبِّ زِدْنِي عِلْمًا',
                  textDirection: TextDirection.rtl,
                  style: TextStyle(color: gold, fontSize: 22, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 16),
                TextField(
                  textDirection: TextDirection.rtl,
                  onChanged: (value) => setState(() => query = value),
                  decoration: InputDecoration(
                    hintText: 'ابحث في عناوين الكتب ونصوصها...',
                    filled: true,
                    fillColor: Colors.white,
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(16),
                      borderSide: BorderSide.none,
                    ),
                    prefixIcon: const Icon(Icons.search),
                  ),
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 18, 14, 8),
            child: Align(
              alignment: Alignment.centerRight,
              child: Text(
                'أقسام المكتبة',
                textDirection: TextDirection.rtl,
                style: TextStyle(color: forest, fontSize: 20, fontWeight: FontWeight.bold),
              ),
            ),
          ),
          SizedBox(
            height: 122,
            child: ListView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 10),
              children: List.generate(categories.length, (index) {
                final selected = category == categories[index];
                return GestureDetector(
                  onTap: () => setState(
                    () => category = selected ? 'الكل' : categories[index],
                  ),
                  child: Container(
                    width: 142,
                    margin: const EdgeInsets.symmetric(horizontal: 5, vertical: 5),
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        colors: selected
                            ? [gold, const Color(0xff9b762f)]
                            : [emerald, forest],
                      ),
                      borderRadius: BorderRadius.circular(18),
                      border: Border.all(color: gold, width: 1.2),
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(icons[index], color: Colors.white, size: 30),
                        const SizedBox(height: 8),
                        Text(
                          categories[index],
                          textDirection: TextDirection.rtl,
                          style: const TextStyle(
                            color: Colors.white,
                            fontWeight: FontWeight.bold,
                            fontSize: 15,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              }),
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 12, 14, 4),
            child: Row(
              children: [
                Text(
                  favorites ? 'الكتب المفضلة' : (category == 'الكل' ? 'كتب المكتبة' : category),
                  textDirection: TextDirection.rtl,
                  style: TextStyle(color: forest, fontWeight: FontWeight.bold, fontSize: 19),
                ),
                const Spacer(),
                Text(
                  'اختر كتاباً للقراءة',
                  style: TextStyle(color: Colors.brown.shade700, fontSize: 12),
                ),
              ],
            ),
          ),
          Expanded(
            child: FutureBuilder<List<Book>>(
              future: widget.store.all(
                query: query,
                category: category,
                favorites: favorites,
              ),
              builder: (context, snapshot) {
                if (!snapshot.hasData) {
                  return const Center(child: CircularProgressIndicator());
                }
                final books = snapshot.data!;
                if (books.isEmpty) {
                  return const Center(
                    child: Text('لا توجد نتائج', textDirection: TextDirection.rtl),
                  );
                }
                return ListView.builder(
                  itemCount: books.length,
                  itemBuilder: (context, index) {
                    final book = books[index];
                    return Card(
                      color: Colors.white,
                      margin: const EdgeInsets.symmetric(horizontal: 13, vertical: 5),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(15),
                        side: const BorderSide(color: Color(0xffdfc98f)),
                      ),
                      child: ListTile(
                        leading: const Icon(Icons.menu_book_rounded, color: emerald, size: 30),
                        title: Text(
                          book.title,
                          textDirection: TextDirection.rtl,
                          style: const TextStyle(fontWeight: FontWeight.bold, color: forest),
                        ),
                        subtitle: Text(
                          '${book.category} • ${book.description}\n${book.text.trim().isEmpty ? 'المتن غير مدرج بعد' : 'المتن متاح للقراءة'}',
                          textDirection: TextDirection.rtl,
                          maxLines: 3,
                          overflow: TextOverflow.ellipsis,
                        ),
                        trailing: const Icon(Icons.chevron_left, color: gold),
                        onTap: () async {
                          await Navigator.push(
                            context,
                            MaterialPageRoute(
                              builder: (_) => ReaderPage(book: book, store: widget.store),
                            ),
                          );
                          if (mounted) setState(() {});
                        },
                      ),
                    );
                  },
                );
              },
            ),
          ),
        ],
      ),
      bottomNavigationBar: const Padding(
        padding: EdgeInsets.all(9),
        child: Text(
          'تُعرض النصوص الموثقة المتاحة فقط',
          textAlign: TextAlign.center,
          style: TextStyle(fontSize: 11, color: forest),
        ),
      ),
    );
  }
}

class ReaderPage extends StatefulWidget{final Book book;final LibraryStore store;const ReaderPage({super.key,required this.book,required this.store});@override State<ReaderPage> createState()=>_ReaderPageState();}
class _ReaderPageState extends State<ReaderPage>{late bool favorite;String explanation='';bool showExplanation=false;final controller=PageController();int page=0;@override void initState(){super.initState();favorite=widget.book.favorite;_loadExplanation();}Future<void> _loadExplanation()async{try{final x=await rootBundle.loadString('assets/explanations/${widget.book.id}.md');if(mounted)setState(()=>explanation=x);}on FlutterError{}}
 List<String> _pages(String source){final clean=source.trim();if(clean.isEmpty)return ['لم يُدرج متن هذا الكتاب في حزمة Android بعد. لن نعرض نصاً غير موثق أو ننشئ متناً بديلاً.'];final paragraphs=clean.split(RegExp(r'\n\s*\n'));final out=<String>[];var buffer='';for(final para in paragraphs){if((buffer+para).length>1050&&buffer.isNotEmpty){out.add(buffer.trim());buffer=para;}else{buffer=buffer.isEmpty?para:'$buffer\n\n$para';}}if(buffer.trim().isNotEmpty)out.add(buffer.trim());return out;}
 @override Widget build(BuildContext context){final content=showExplanation?(explanation.isEmpty?'لا يتوفر شرح مستقل لهذا العنوان في هذه النسخة بعد.':explanation):widget.book.text;final pages=_pages(content);if(page>=pages.length)page=pages.length-1;return Scaffold(appBar:AppBar(backgroundColor:forest,foregroundColor:gold,title:Text(widget.book.title,maxLines:1,overflow:TextOverflow.ellipsis),actions:[IconButton(icon:const Icon(Icons.info_outline),onPressed:()=>showDialog(context:context,builder:(_)=>AlertDialog(title:Text(widget.book.title,textDirection:TextDirection.rtl),content:Text('${widget.book.category}\n\n${widget.book.description}\n\nيجب مقابلة النص على طبعة محققة قبل اعتماده.',textDirection:TextDirection.rtl)))),IconButton(icon:Icon(favorite?Icons.favorite:Icons.favorite_border),onPressed:()async{await widget.store.toggleFavorite(widget.book);setState(()=>favorite=!favorite);})]),body:Column(children:[Padding(padding:const EdgeInsets.all(12),child:Row(children:[ChoiceChip(label:const Text('المتن'),selected:!showExplanation,onSelected:(_)=>setState(()=>showExplanation=false)),const SizedBox(width:8),ChoiceChip(label:const Text('الشرح'),selected:showExplanation,onSelected:(_)=>setState(()=>showExplanation=true)),const Spacer(),Text(widget.book.category,style:const TextStyle(color:emerald,fontWeight:FontWeight.bold))])),Expanded(child:Directionality(textDirection:TextDirection.rtl,child:PageView.builder(controller:controller,itemCount:pages.length,onPageChanged:(v)=>setState(()=>page=v),itemBuilder:(c,i)=>Container(margin:const EdgeInsets.fromLTRB(13,5,13,14),padding:const EdgeInsets.all(22),decoration:BoxDecoration(color:const Color(0xfffffcf3),borderRadius:BorderRadius.circular(13),border:Border.all(color:gold,width:1.2),boxShadow:const [BoxShadow(color:Color(0x18000000),blurRadius:8)]),child:Column(children:[Text(widget.book.title,textDirection:TextDirection.rtl,textAlign:TextAlign.center,style:const TextStyle(color:forest,fontWeight:FontWeight.bold,fontSize:18)),const Divider(color:gold,height:30),Expanded(child:SingleChildScrollView(child:SelectableText(pages[i],textDirection:TextDirection.rtl,textAlign:TextAlign.justify,style:const TextStyle(fontSize:19,height:2,color:Color(0xff2c2a24))))),const Divider(color:gold),Text('صفحة ${i+1} من ${pages.length}',style:const TextStyle(color:forest,fontSize:12))]))))),Padding(padding:const EdgeInsets.fromLTRB(14,0,14,14),child:Row(mainAxisAlignment:MainAxisAlignment.spaceBetween,children:[const Text('اسحب يميناً أو يساراً لتقليب الصفحات',style:TextStyle(fontSize:11,color:forest)),TextButton.icon(onPressed:()=>showDialog(context:context,builder:(_)=>AlertDialog(title:const Text('التسجيل الصوتي'),content:const Text('التسجيل الصوتي البشري غير متوفر لهذا الكتاب حالياً.'),actions:[TextButton(onPressed:()=>Navigator.pop(context),child:const Text('حسناً'))])),icon:const Icon(Icons.headphones),label:const Text('الصوت'))]))]));}
}
class BiographyPage extends StatelessWidget{const BiographyPage({super.key});@override Widget build(BuildContext context)=>Scaffold(appBar:AppBar(title:const Text('ترجمة الإمام المؤلف')),body:FutureBuilder<String>(future:rootBundle.loadString('assets/biography.md'),builder:(c,s){if(s.connectionState!=ConnectionState.done)return const Center(child:CircularProgressIndicator());if(s.hasError||!s.hasData)return const Center(child:Text('تعذر تحميل الترجمة.'));return SingleChildScrollView(padding:const EdgeInsets.all(20),child:SelectableText(s.data!,textDirection:TextDirection.rtl,style:const TextStyle(fontSize:17,height:2)));}));}
