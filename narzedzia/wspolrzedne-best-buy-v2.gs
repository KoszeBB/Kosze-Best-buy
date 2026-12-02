/**
 * Best Buy – dopisuje współrzędne (lat / lon) do listy sklepów. Wersja 2.
 * Działa na arkuszu z kolumnami: Akronim, Miasto, Kod p., Ulica (+ dowolne inne).
 * Uzupełnia tylko puste wiersze w kolumnach: lat, lon, dokładność, adres Google.
 * Sklepy, które były już na mapie, mają współrzędne wpisane wcześniej – zostaną pominięte.
 * Można uruchomić kilka razy – za każdym razem kontynuuje od miejsca, w którym skończył.
 */
function dodajWspolrzedne() {
  // Sklepy, których prawdziwy adres jest inny niż w kolumnach Miasto/Ulica
  var POPRAWKI = {
    'GLE-LECLER1': 'ul. Rybnicka 148, 44-100 Gliwice',
    'OSALECLERC': 'ul. Jana Pawła II 4, 07-400 Ostrołęka',
    'O-WILECLERC': 'ul. Limanowskiego 8, Ostrów Wielkopolski',
    'JAO-PSBGRUP2': 'ul. Floriańska 121, Jasło'
  };

  var sh = SpreadsheetApp.getActiveSheet();
  var last = sh.getLastRow(), lastCol = sh.getLastColumn();
  var hdr = sh.getRange(1, 1, 1, lastCol).getValues()[0].map(function (h) { return String(h).trim(); });
  function kol(nazwa) { return hdr.indexOf(nazwa); }
  var cAk = kol('Akronim'), cMiasto = kol('Miasto'), cKod = kol('Kod p.'), cUlica = kol('Ulica');
  if (cAk < 0 || cMiasto < 0 || cUlica < 0) {
    SpreadsheetApp.getUi().alert('Brakuje kolumn Akronim / Miasto / Ulica w pierwszym wierszu.');
    return;
  }
  var cLat = kol('lat');
  if (cLat < 0) {                                   // dopisz kolumny wynikowe na końcu
    cLat = lastCol;
    sh.getRange(1, cLat + 1, 1, 4).setValues([['lat', 'lon', 'dokładność', 'adres Google']]);
  }

  var data = sh.getRange(2, 1, last - 1, Math.max(lastCol, cLat + 4)).getValues();
  var geo = Maps.newGeocoder().setRegion('pl').setLanguage('pl');
  var start = Date.now(), zrobione = 0;

  for (var i = 0; i < data.length; i++) {
    var row = data[i];
    if (row[cLat] !== '' && row[cLat] !== null) continue;      // ma już współrzędne
    if (Date.now() - start > 5 * 60 * 1000) {
      SpreadsheetApp.getUi().alert('Zrobione do wiersza ' + (i + 1) + '. Uruchom skrypt jeszcze raz, żeby dokończyć.');
      return;
    }
    var ak = String(row[cAk]).trim();
    var miasto = String(row[cMiasto] || '').trim();
    var kod = cKod >= 0 ? String(row[cKod] || '').trim() : '';
    var adres = POPRAWKI[ak] || (String(row[cUlica] || '').trim() + ', ' + (kod ? kod + ' ' : '') + miasto);
    var wynik = ['', '', 'nie znaleziono', ''];
    try {
      var r = geo.geocode(adres + ', Polska');
      if (r.status === 'OK' && r.results.length) {
        var g = r.results[0];
        wynik = [g.geometry.location.lat, g.geometry.location.lng,
                 g.geometry.location_type + (g.partial_match ? ' (częściowe)' : ''),
                 g.formatted_address];
      }
    } catch (e) {
      wynik[2] = 'błąd: ' + e.message;
    }
    sh.getRange(i + 2, cLat + 1, 1, 4).setValues([wynik]);
    zrobione++;
    Utilities.sleep(150);
  }
  SpreadsheetApp.getUi().alert('Gotowe – uzupełniono ' + zrobione + ' sklepów.');
}
