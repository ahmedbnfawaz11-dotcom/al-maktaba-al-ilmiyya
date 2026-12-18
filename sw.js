const CACHE_NAME = "ilm-library-v20";
const APP_FILES = [
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./icon.svg",
  "./texts/kitab-al-tawhid.md",
  "./texts/usul-thalatha.md",
  "./texts/al-qawaid-al-arba.md",
  "./texts/kashf-al-shubuhat.md",
  "./texts/nawaqid-al-islam.md",
  "./texts/fadl-al-islam.md",
  "./texts/masail-al-jahiliyyah.md",
  "./texts/shurut-al-salah.md",
  "./texts/adab-al-mashy.md",
  "./texts/mukhtasar-sirat-al-nabawiyya-shamela.md",
  "./texts/usul-al-iman.md",
  "./texts/mufid-al-mustafid.md",
  "./texts/majmuat-rasail-tawhid-iman.md",
  "./texts/aqidat-al-firqa-al-najiya.md",
  "./texts/kitab-al-kabair.md",
  "./texts/al-usul-al-sittah.md",
  "./texts/kitab-al-taharah-shamela.md",
  "./texts/arba-qawaid.md",
  "./texts/mabahith-al-ijtihad.md",
  "./texts/ahkam-tamanni-al-mawt.md",
  "./texts/mukhtasar-al-insaf.md",
  "./texts/fatawa-wa-masail.md",
  "./texts/mukhtasar-zad-al-maad.md",
  "./texts/al-rasail-al-shakhsiyya.md",
  "./texts/khutab-minbariyya.md",
  "./texts/fawaid-hudaybiyya.md",
  "./texts/mukhtasar-sirat-al-rasul.md",
  "./texts/tafsir-ayat-min-al-quran.md",
  "./texts/mukhtasar-tafsir-al-anfal.md",
  "./texts/fadael-al-quran.md",
  "./texts/majmuat-al-hadith-fiqh.md",
  "./texts/radd-al-rawafid.md",
  "./texts/al-masail-min-kalam-ibn-taymiyya.md",
  "./texts/kitab-al-tawhid-guide.md",
  "./texts/masail-al-jahiliyyah-guide.md",
  "./texts/adab-al-mashy-guide.md",
  "./texts/mukhtasar-sirat-guide.md",
  "./texts/usul-al-iman-guide.md"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache =>
      Promise.allSettled(APP_FILES.map(file => cache.add(file)))
    )
  );
  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", event => {
  if (event.request.method !== "GET") return;
  event.respondWith(
    caches.match(event.request).then(cached => {
      if (cached) return cached;
      return fetch(event.request).then(response => {
        if (response && response.ok) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(event.request, copy));
        }
        return response;
      }).catch(() => {
        if (event.request.mode === "navigate") return caches.match("./index.html");
        return new Response("هذا المحتوى غير متاح دون اتصال بعد. افتح التطبيق بالإنترنت مرة واحدة لتحميله.", {
          status: 503,
          headers: {"Content-Type":"text/plain; charset=utf-8"}
        });
      });
    })
  );
});
