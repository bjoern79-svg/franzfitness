import json
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
URL = "http://localhost:8765/index.html"
res = []
errs = []
def ok(name, cond, info=""):
    res.append((name, bool(cond), info))
    print(("PASS " if cond else "FAIL ") + name, info)
with sync_playwright() as p:
    b = p.chromium.launch()
    dev = dict(p.devices["iPhone 13"])
    dev["device_scale_factor"] = 2
    ctx = b.new_context(**dev)
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(m.type + ": " + m.text) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.goto(URL + "?heute=2026-11-20")
    pg.wait_for_timeout(600)
    start = pg.inner_text("#app")
    ok("Laden ohne Konsolenfehler", not errs, "; ".join(errs))
    ok("Start Screen ist Tagesfitness", "Tagesakku" in start and "HRV und Balance" in start and pg.locator('.nav button.on').get_attribute("data-tab") == "tagesfitness", start[:180])
    ok("Tagesfitness startet mit 31.12.2026", "31.12." in start and "Stand 31.12.2026, 09:28 Uhr MEZ" in start, start[:220])
    ok("Tagesfitness ohne persönlichen Namen", "Bjoern" not in start and "Bjoern" not in pg.inner_text("body"))
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(250)
    txt = pg.inner_text("#app")
    ok("Tag 1 zeigt Start 20.11.2026", "Tag 1 / Start 20.11.2026" in txt)
    ok("Tag 1 ist Einheit A", "Heute: Einheit A" in txt)
    ok("Woche 1 hat 7 Übungen A", pg.locator(".ex").count() == 7, str(pg.locator(".ex").count()))
    ok("Erste Übung ist Kurzhantel Bankdrücken", "Kurzhantel Bankdrücken flach" in txt)
    ok("Ersatz Chest Press steht dabei", "Insignia Series Chest Press" in txt)
    names = pg.evaluate("() => [...document.querySelectorAll('.exn')].map(e => e.textContent)")
    ok("Reihenfolge Einheit A", names == [
        "1. Kurzhantel Bankdrücken flach", "2. Schrägpresse scheibenbeladen", "3. Latzug",
        "4. Einarmiges Kurzhantelrudern", "5. Goblet Squat", "6. Bizepscurl Kurzhanteln", "7. Trizepsdrücken mit Seil"], " | ".join(names))
    pg.fill('[data-in="1:0|kh_bank|0|kg"]', "20")
    pg.fill('[data-in="1:0|kh_bank|0|r"]', "10")
    pg.click('[data-set^="1:0|kh_bank|0"]')
    pg.wait_for_timeout(400)
    st = pg.evaluate("JSON.parse(localStorage.getItem('franz-fitness-app-v1'))")
    ok("Satz gespeichert unter altem Schlüssel", st["logs"]["1:0"]["kh_bank"][0]["kg"] == 20 and st["logs"]["1:0"]["kh_bank"][0]["done"] is True)
    ok("Pausentimer läuft", "on" in pg.get_attribute("#timer", "class"), pg.inner_text("#tt"))
    ok("Timer zeigt Pause", pg.inner_text("#tl").strip() == "PAUSE")
    num_px = pg.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#tt')).fontSize)")
    ok("Timer Zahl füllt die Breite", num_px >= 90, str(num_px))
    ok("Timer Knöpfe Start Stopp Weiter", all(x in pg.inner_text("#timer") for x in ("Start", "Stopp", "Weiter")))
    ok("XP für Satz", pg.evaluate("FF.xpInfo().xp") == 5, str(pg.evaluate("FF.xpInfo().xp")))
    pg.locator('[data-act="1:co4"]').first.click()
    pg.wait_for_timeout(200)
    ok("Core Tag gibt 20 XP", pg.evaluate("FF.xpInfo().xp") == 25, str(pg.evaluate("FF.xpInfo().xp")))
    ok("Core Karte ohne Gedankenstrich", "–" not in pg.inner_text("#corecard") and "—" not in pg.inner_text("#corecard") and "Core Training" in pg.inner_text("#corecard"))
    bonus = pg.evaluate("""() => {
      const s = FF.S();
      s.act['1:co5'] = true;
      const zwei = FF.xpInfo().xp;
      s.act['1:co6'] = true;
      return {zwei, drei: FF.xpInfo().xp, goal: FF.coreGoal(1)};
    }""")
    ok("Core Woche 1: Bonus ab 2 Tagen, Extra am dritten", bonus["goal"] == 2 and bonus["zwei"] == 95 and bonus["drei"] == 135, str(bonus))
    pg.reload()
    pg.wait_for_timeout(500)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    ok("Neuladen behält Gewicht", pg.input_value('[data-in="1:0|kh_bank|0|kg"]') == "20")
    pg.click('[data-guide="kh_bank"]')
    pg.wait_for_timeout(200)
    sheet = pg.inner_text("#sheet")
    ok("Anleitung mit Bild und Ersatz", "Typische Fehler" in sheet and "Insignia Series Chest Press" in sheet and pg.locator("#sheet img.fig").count() == 1)
    ok("Anleitung groß und mit Stichwort", "An der Brust" in sheet and "Rot zeigt den Zielmuskel" in sheet)
    ok("Bankdrücken zeigt Hauptmuskel und Muskelbild", "Hauptmuskeln" in sheet and "Brust" in sheet and "Trizeps" in sheet and pg.locator("#sheet img.muscleimg").count() == 1)
    ok("Bestehender Videolink bleibt in der Anleitung", "Video ansehen" in sheet)
    ok("Jede Übung hat eine eigene Skizze", pg.evaluate("() => FF.exerciseIds().every(id => FF.hasFig(id))"))
    pg.click("[data-close]")
    links = pg.evaluate("""() => [...document.querySelectorAll('a.vlink')].map(a => ({t: a.textContent, h: a.href, target: a.target, rel: a.rel}))""")
    ok("Video ansehen öffnet in neuem Tab", bool(links) and all(x["t"] == "Video ansehen" and x["target"] == "_blank" and "noopener" in x["rel"] and "https://www.youtube.com/watch?v=" in x["h"] for x in links), str(len(links)))
    ok("Bankdrücken hat ein geprüftes Video", any("M0tN99QgPyU" in x["h"] for x in links))
    ok("Schrägpresse und Kurzhantelrudern haben ein Video", pg.evaluate("""() => {
      const row = [...document.querySelectorAll('.ex')].find(b => b.textContent.includes('Schrägpresse scheibenbeladen'));
      const rud = [...document.querySelectorAll('.ex')].find(b => b.textContent.includes('Kurzhantelrudern'));
      const href = el => (el && el.querySelector('a.vlink') || {}).href || '';
      return !!row && !!rud && href(row).includes('bmV0SFxoJ30') && href(rud).includes('zTd2ifhrQcI');
    }"""))
    ok("Woche 1 Freitag und Sonntag", pg.evaluate("""() => {
      const a = FF.sess(1,0), b = FF.sess(1,1);
      return a.date.getFullYear()===2026 && a.date.getMonth()===10 && a.date.getDate()===20 && a.date.getDay()===5 && a.unit==="A"
        && b.date.getDate()===22 && b.date.getDay()===0 && b.unit==="B" && FF.sess(1,2)===null;
    }"""))
    ok("Woche 2 Montag A, Mittwoch B, Samstag A", pg.evaluate("""() => {
      const a = FF.sess(2,0), b = FF.sess(2,1), c = FF.sess(2,2);
      return a.date.getDate()===23 && a.date.getMonth()===10 && a.date.getDay()===1 && a.unit==="A"
        && b.date.getDate()===25 && b.date.getDay()===3 && b.unit==="B"
        && c.date.getDate()===28 && c.date.getDay()===6 && c.unit==="A";
    }"""))
    ok("Sonntag als dritter Tag ab Woche 2", pg.evaluate("() => { FF.S().set.we='so'; const d = FF.sess(2,2); FF.S().set.we='sa'; return d.date.getDay()===0 && d.date.getDate()===29; }"))
    ok("Deload Woche 12 beginnt Mo 1.2.2027 mit 2 Sätzen", pg.evaluate("""() => {
      const d = FF.sess(12,0);
      return d.date.getFullYear()===2027 && d.date.getMonth()===1 && d.date.getDate()===1 && FF.setsFor(12,0,0,'A')===2 && FF.setsFor(12,0,2,'A')===2;
    }"""))
    ok("Ab Woche 4 hat Bankdrücken 3 Sätze, auch in Einheit 3", pg.evaluate("[FF.setsFor(4,0,0,'A'), FF.setsFor(4,2,0,'A'), FF.setsFor(3,0,0,'A')]") == [3, 3, 2])
    ok("Woche 21 endet So 11.4.2027", pg.evaluate("""() => {
      const end = new Date(2026,10,16); end.setDate(end.getDate()+20*7+6);
      const mon = FF.sess(21,0).date;
      return end.getFullYear()===2027 && end.getMonth()===3 && end.getDate()===11 && mon.getDate()===5 && mon.getMonth()===3;
    }"""))
    pg.click('[data-tab="fort"]')
    pg.wait_for_timeout(200)
    ok("Checkwochen bleiben 4, 8, 12, 16, 20, 21", "Woche 4, 8, 12, 16, 20 und 21" in pg.inner_text("#app"))
    pg.click('[data-tab="heute"]')
    pg.goto(URL + "?heute=2026-11-19")
    pg.wait_for_timeout(300)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    pre = pg.inner_text("#app")
    ok("19.11. zeigt Countdown auf Tag 1", "Tag 1 / Start 20.11.2026" in pre and "Noch 1 Tag bis zum Start" in pre and "Heute: Einheit A" not in pre)
    pg.goto(URL + "?heute=2027-02-01")
    pg.wait_for_timeout(300)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    ok("1.2.2027 zeigt Deload", "Deload" in pg.inner_text("#app") and "Woche 12 von 21" in pg.inner_text("#app"))
    pg.goto(URL + "?heute=2026-11-20")
    pg.wait_for_timeout(200)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    def ms(y, m, d):
        return int(datetime(y, m, d, 8).timestamp() * 1000)
    old = {"v":1,"set":{"we":"sa","shift":{"2:1":4}},"done":{"1:0": ms(2026,11,10), "2:1": ms(2026,11,20)},
           "logs":{"1:0":{"brustpresse":[{"kg":40,"r":10,"done":True,"t":ms(2026,11,10)}]},
                   "2:1":{"brustpresse":[{"kg":42.5,"r":8,"done":True,"t":ms(2026,11,20)}]}},
           "act":{"1:st0":True,"3:sw":True},"meas":{"0:kg":"113","1:kg":"112","2:kg":"111,5"},"seen":[],"lvl":1,"okSeen":[1]}
    pg.evaluate("s => localStorage.setItem('franz-fitness-app-v1', JSON.stringify(s))", old)
    pg.reload()
    pg.wait_for_timeout(400)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    mig = pg.evaluate("""() => {
      const s = FF.S();
      return {cal:s.cal, done:Object.keys(s.done), hasOld:!!(s.logs['1:0']&&s.logs['1:0'].brustpresse),
        remapped:!!(s.logs['1:0']&&s.logs['1:0'].brustpresse),
        archive:(s.archive.sessions||[]).length, meas1:s.meas['1:kg']||'', meas0:s.meas['0:kg']||'',
        act:!!s.act['2:sw'], total:FF.stats().total, xp:FF.xpInfo().xp};
    }""")
    ok("Migration behält den Schlüssel und setzt den Kalender", mig["cal"] == "tag1-2026-11-20", json.dumps(mig))
    ok("Eintrag vor dem 20.11. zählt nicht und liegt im Archiv", mig["archive"] >= 1 and mig["total"] == 1, json.dumps(mig))
    ok("Freitag 20.11. aus dem alten Plan liegt auf Tag 1", mig["remapped"] is True and "1:0" in mig["done"])
    ok("Messwert vor dem Start wandert nicht in Woche 1", mig["meas0"] == "113" and mig["meas1"] == "111,5", json.dumps(mig))
    pg.click('[data-tab="mehr"]')
    pg.wait_for_timeout(200)
    ok("Frühere Einträge sind sichtbar", "Frühere Einträge" in pg.inner_text("#app") and "Brustpresse" in pg.inner_text("#app"))
    # Einheit B am Sonntag der Woche 1
    pg.goto(URL + "?heute=2026-11-22")
    pg.wait_for_timeout(400)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    bt = pg.inner_text("#app")
    ok("Sonntag 22.11. ist Einheit B", "Heute: Einheit B" in bt and "Seitheben Kurzhanteln" in bt and "Trizepsstrecker" in bt)
    ok("Keine Fehler im gesamten Test", not errs, "; ".join(errs))
    b.close()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    e2 = []
    pg.on("console", lambda m: e2.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: e2.append(str(e)))
    pg.goto(ROOT.joinpath("index.html").as_uri())
    pg.wait_for_timeout(500)
    ok("Laden per file:// ohne Fehler", not e2 and "Franz Fitness" in pg.inner_text("body"), "; ".join(e2))
    b.close()

def tz_case(tz, script):
    ctx = b.new_context(timezone_id=tz, viewport={"width": 390, "height": 844}, locale="de-DE")
    pg = ctx.new_page()
    pg.goto(URL + "?heute=2026-11-24")
    pg.wait_for_timeout(400)
    out = pg.evaluate(script)
    ctx.close()
    return out

with sync_playwright() as p:
    b = p.chromium.launch()
    sao = tz_case("America/Sao_Paulo", """() => {
      const ts = new Date(2026, 10, 24, 22, 30).getTime();
      const utc = new Date(ts).toISOString().slice(0, 10);
      const day = FF.localDay(ts);
      const s = FF.S();
      s.done = {"2:1": ts};
      s.logs = {"2:1": {"hammer": [{kg: 12, r: 10, done: true, t: ts}]}};
      FF.save();
      const shown = FF.shownDate(2, 1);
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      return {
        utc, localDate: day.getDate(), localWd: day.getDay(),
        shownDate: shown.getDate(), shownWd: shown.getDay(),
        planWd: FF.sess(2, 1).date.getDay(), planDate: FF.sess(2, 1).date.getDate(),
        keptNumber: typeof raw.done["2:1"] === "number" && raw.done["2:1"] === ts,
        keptLog: raw.logs["2:1"].hammer[0].kg === 12
      };
    }""")
    ok("Sao Paulo: Dienstagabend ist nicht der UTC Mittwoch", sao["utc"] == "2026-11-25" and sao["localDate"] == 24 and sao["localWd"] == 2, json.dumps(sao))
    ok("Anzeige nimmt den lokalen Tag, nicht den Plan Mittwoch", sao["planWd"] == 3 and sao["planDate"] == 25 and sao["shownDate"] == 24 and sao["shownWd"] == 2, json.dumps(sao))
    ok("Alter Zahlenstempel und Satz bleiben erhalten", sao["keptNumber"] and sao["keptLog"], json.dumps(sao))
    ctx = b.new_context(timezone_id="America/Sao_Paulo", viewport={"width": 390, "height": 844}, locale="de-DE")
    pg = ctx.new_page()
    pg.goto(URL + "?heute=2026-11-24")
    pg.wait_for_timeout(300)
    pg.evaluate("""() => {
      const ts = new Date(2026, 10, 24, 22, 30).getTime();
      const s = FF.S();
      s.done = {"2:1": ts};
      s.logs = {"2:1": {"hammer": [{kg: 12, r: 10, done: true, t: ts}]}};
      FF.save();
    }""")
    pg.reload()
    pg.wait_for_timeout(400)
    pg.click('[data-tab="woche"]')
    pg.click('[data-wkopen="2"]')
    pg.wait_for_timeout(200)
    week = pg.inner_text("#app")
    ok("Wochenansicht zeigt Di 24.11. statt Mi", "Di 24.11." in week and "Plan war Mi 25.11." in week, week[week.find("Di"):week.find("Di")+80] if "Di" in week else week[:200])
    kept = pg.evaluate("""() => {
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      return typeof raw.done["2:1"] === "number" && raw.logs["2:1"].hammer[0].r === 10;
    }""")
    ok("Nach Neuladen sind Eintrag und Satz noch da", kept)
    ctx.close()
    ber = tz_case("Europe/Berlin", """() => {
      const early = new Date(2026, 10, 24, 0, 30).getTime();
      const utc = new Date(early).toISOString().slice(0, 10);
      const day = FF.localDay(early);
      const stamp = FF.stampDone(early);
      const stored = {t: Date.parse("2026-11-25T01:30:00.000Z"), y: 2026, m: 11, d: 24};
      const s = FF.S();
      s.done = {"2:1": stored, "2:0": early};
      s.logs = {"2:0": {"kh_bank": [{kg: 20, r: 8, done: true, t: early}]}};
      FF.save();
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      const earlyShown = FF.shownDate(2, 0);
      const storedShown = FF.shownDate(2, 1);
      return {
        utc, localDate: day.getDate(), localWd: day.getDay(),
        stampD: stamp.d, stampM: stamp.m, stampY: stamp.y,
        earlyDate: earlyShown.getDate(), earlyWd: earlyShown.getDay(),
        storedDate: storedShown.getDate(), storedWd: storedShown.getDay(),
        rawDay: raw.done["2:1"].d, rawLog: raw.logs["2:0"].kh_bank[0].kg
      };
    }""")
    ok("Berlin: Dienstag 0:30 bleibt Dienstag, UTC wäre Montag", ber["utc"] == "2026-11-23" and ber["localDate"] == 24 and ber["localWd"] == 2 and ber["stampD"] == 24 and ber["earlyDate"] == 24 and ber["earlyWd"] == 2, json.dumps(ber))
    ok("Gespeicherter lokaler Tag bleibt Dienstag, auch wenn der Zeitstempel in Berlin schon Mittwoch ist", ber["storedDate"] == 24 and ber["storedWd"] == 2 and ber["rawDay"] == 24 and ber["rawLog"] == 20, json.dumps(ber))
    b.close()
sw = (ROOT / "sw.js").read_text(encoding="utf-8")
ok("Service Worker Cache ist franz-fitness-v14", 'const C="franz-fitness-v14"' in sw)
ok("Service Worker speichert die Muskelclips", "./muscles/schraegbank.mp4" in sw and "./muscles/fliegende.mp4" in sw)

with sync_playwright() as p:
    b = p.chromium.launch()
    dev = dict(p.devices["iPhone SE"])
    ctx = b.new_context(**dev, timezone_id="Europe/Berlin", locale="de-DE")
    pg = ctx.new_page()
    e3 = []
    pg.on("console", lambda m: e3.append(m.type + ": " + m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: e3.append("pageerror: " + str(e)))
    pg.goto(URL + "?heute=2026-11-29")
    pg.wait_for_timeout(500)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    shut = pg.evaluate("""() => {
      const head = document.querySelector("[data-wtoggle]");
      const r = head.getBoundingClientRect();
      const before = localStorage.getItem("franz-fitness-app-v1");
      return {
        title: head.innerText.replace(/\\s+/g, " ").trim(),
        expanded: head.getAttribute("aria-expanded"),
        rows: document.querySelectorAll("[data-wrow]").length,
        h: r.height,
        before
      };
    }""")
    ok("Wochenansicht ist zu und zeigt die Kurzübersicht", shut["expanded"] == "false" and shut["rows"] == 0 and "Wochenansicht Woche 2 ▸" in shut["title"] and "Mo A · Mi B · Sa A" in shut["title"], shut["title"])
    ok("Kopfzeile ist ein großer Tippbereich", shut["h"] >= 44, str(shut["h"]))
    pg.click("[data-wtoggle]")
    pg.wait_for_timeout(200)
    sameSave = pg.evaluate("""(before) => localStorage.getItem("franz-fitness-app-v1") === before && localStorage.getItem("franz-fitness-week-open") === "1" """, shut["before"])
    ok("Aufklappen merkt sich den Zustand und lässt die Trainingsdaten stehen", sameSave)
    plan = pg.evaluate("""() => ({
      rows: [...document.querySelectorAll("[data-wrow]")].map(e => e.getAttribute("data-wrow")),
      mon: (document.querySelector('[data-wrow="2026-11-23"]') || {}).innerText || "",
      tue: (document.querySelector('[data-wrow="2026-11-24"]') || {}).innerText || "",
      text: document.querySelector(".wview").innerText,
      overflow: document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
      fonts: {
        day: parseFloat(getComputedStyle(document.querySelector(".wview .wday b")).fontSize),
        btn: parseFloat(getComputedStyle(document.querySelector(".wview .seg button")).fontSize),
        sel: parseFloat(getComputedStyle(document.querySelector(".wview select")).fontSize),
        h: parseFloat(getComputedStyle(document.querySelector(".wview .seg button")).minHeight)
      }
    })""")
    ok("Wochenansicht zeigt alle 7 Tage", plan["rows"] == ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27", "2026-11-28", "2026-11-29"], " ".join(plan["rows"]))
    ok("Vorgabe ist der Plan, Montag A und Dienstag Ruhetag", "Plan: Mo 23.11. A, Mi 25.11. B, Sa 28.11. A" in plan["text"] and "Training A" in plan["mon"] and "Ruhetag" in plan["tue"], plan["mon"][:80])
    ok("iPhone SE ohne seitliches Scrollen", plan["overflow"], str(plan["overflow"]))
    ok("Wochenansicht groß lesbar", plan["fonts"]["day"] >= 18 and plan["fonts"]["btn"] >= 18 and plan["fonts"]["sel"] >= 18 and plan["fonts"]["h"] >= 44, str(plan["fonts"]))
    fri = pg.evaluate("""() => {
      const t = new Date(2026, 10, 27, 21, 30).getTime();
      const s = FF.S();
      s.logs["2:2"] = {kh_bank: [{kg: 10, r: 12, done: true, t: t}, {kg: 12, r: 12, done: true, t: t + 1000}]};
      FF.save();
      return t;
    }""")
    pg.goto(URL + "?heute=2026-11-27")
    pg.wait_for_timeout(400)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    pg.click('[data-finish="2:2"]')
    pg.wait_for_timeout(400)
    done = pg.evaluate("""() => {
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      return {d: raw.done["2:2"].d, m: raw.done["2:2"].m, from: raw.done["2:2"].from, kg: raw.logs["2:2"].kh_bank[0].kg, key: !!raw.logs};
    }""")
    ok("Abschluss nimmt den Tag des ersten Satzes, nicht die Uhr beim Tippen", done["d"] == 27 and done["m"] == 11 and done["from"] == "sets" and done["kg"] == 10, str(done))
    pg.goto(URL + "?heute=2026-11-29")
    pg.wait_for_timeout(300)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    pg.evaluate("""() => {
      const fri = new Date(2026, 10, 27, 18, 0).getTime();
      const sat = new Date(2026, 10, 28, 0, 20).getTime();
      const tue = new Date(2026, 10, 24, 18, 0).getTime();
      const s = FF.S();
      s.set.we = "so";
      s.set.place = {};
      s.set.unit = {};
      s.done = {
        "2:0": {t: sat, y: 2026, m: 11, d: 28},
        "2:1": {t: tue, y: 2026, m: 11, d: 24}
      };
      s.logs = {
        "2:0": {kh_bank: [
          {kg: 10, r: 12, done: true, t: fri},
          {kg: 12, r: 12, done: true, t: fri + 1000},
          {kg: 16, r: 12, done: true, t: fri + 2000},
          {kg: 18, r: 10, done: true, t: fri + 3000}
        ]},
        "2:1": {hammer: [{kg: 12, r: 10, done: true, t: tue}]},
        "2:2": {kh_bank: [
          {kg: 10, r: 12, done: true, t: fri},
          {kg: 12, r: 12, done: true, t: fri},
          {kg: 14, r: 12, done: true, t: fri},
          {kg: 16, r: 10, done: true, t: fri}
        ]}
      };
      FF.save();
    }""")
    pg.reload()
    pg.wait_for_timeout(500)
    pg.reload()
    pg.wait_for_timeout(400)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    state = pg.evaluate("""() => {
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      const buttons = [...document.querySelectorAll(".grid3 [data-open]")].map(b => b.innerText.replace(/\\s+/g, " ").trim());
      const sun = document.querySelector("#sess").innerText;
      const parked = (raw.archive && raw.archive.openSets) || [];
      const parkedKg = parked.some(p => (p.sets || []).some(x => x && x.kg === 14));
      return {
        buttons, sunHasBank: sun.includes("Kurzhantel Bankdrücken"),
        sunChecks: document.querySelectorAll("#sess .ok.on").length,
        sunUnit: FF.sess(2, 2).unit,
        fri: raw.done["2:0"] && raw.done["2:0"].d,
        heavy: raw.logs["2:0"].kh_bank[3].kg,
        tue: raw.logs["2:1"].hammer[0].kg,
        parkedKg, parkedN: parked.length,
        hero: document.querySelector(".hero").innerText
      };
    }""")
    ok("Woche 2 steht chronologisch Di, Fr, So", state["buttons"][0].startswith("Di 24.11.") and state["buttons"][1].startswith("Fr 27.11.") and state["buttons"][2].startswith("So 29.11."), " | ".join(state["buttons"]))
    ok("Freitag bleibt A mit den echten Sätzen, Sonntag wird B ohne fremde Haken", "A" in state["buttons"][1] and state["sunUnit"] == "B" and not state["sunHasBank"] and state["sunChecks"] == 0 and state["heavy"] == 18 and state["tue"] == 12, str(state))
    ok("Fremde Sätze bleiben gespeichert und werden nicht doppelt abgelegt", state["parkedKg"] and state["parkedN"] == 1, str(state["parkedN"]))
    ok("Sonntag ist heute Einheit B", "Heute: Einheit B" in state["hero"], state["hero"][:120])
    pg.select_option('[data-wday="2:0"]', "3")
    pg.wait_for_timeout(300)
    moved = pg.evaluate("""() => {
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      const buttons = [...document.querySelectorAll(".grid3 [data-open]")].map(b => b.innerText.replace(/\\s+/g, " ").trim());
      return {place: raw.set.place["2:0"], from: raw.done["2:0"].from, d: raw.done["2:0"].d, kg: raw.logs["2:0"].kh_bank[3].kg, buttons};
    }""")
    ok("Erledigte Einheit lässt sich auf Donnerstag legen, Sätze bleiben", moved["place"] == 3 and moved["from"] == "user" and moved["d"] == 26 and moved["kg"] == 18 and any(t.startswith("Do 26.11.") for t in moved["buttons"]), str(moved))
    pg.reload()
    pg.wait_for_timeout(400)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    stuck = pg.evaluate("""() => {
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      return raw.done["2:0"].d === 26 && raw.done["2:0"].from === "user" && raw.logs["2:0"].kh_bank[0].kg === 10;
    }""")
    ok("Eigenes Datum bleibt nach Neuladen, auch wenn die Sätze früher sind", stuck)
    pg.select_option('[data-wday="2:0"]', "4")
    pg.wait_for_timeout(300)
    pg.click('[data-open="2:0"]')
    pg.wait_for_timeout(200)
    pg.locator('[data-when="2:0"]').fill("2026-11-27")
    pg.wait_for_timeout(300)
    dated = pg.evaluate("""() => {
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      const on = document.querySelector('[data-wrow="2026-11-27"] [data-wunit="2:0|A"]').classList.contains("on");
      return {d: raw.done["2:0"].d, from: raw.done["2:0"].from, place: raw.set.place["2:0"], on, kg: raw.logs["2:0"].kh_bank[3].kg};
    }""")
    ok("Datum ändern setzt Freitag und lässt die Sätze stehen", dated["d"] == 27 and dated["from"] == "user" and dated["place"] == 4 and dated["on"] and dated["kg"] == 18, str(dated))
    pg.click('[data-open="2:2"]')
    pg.wait_for_timeout(200)
    pg.click('[data-wrow="2026-11-29"] [data-wunit="2:2|A"]')
    pg.wait_for_timeout(250)
    asA = pg.evaluate("""() => ({
      unit: FF.sess(2, 2).unit,
      bank: document.querySelector("#sess").innerText.includes("Kurzhantel Bankdrücken"),
      checks: document.querySelectorAll("#sess .ok.on").length,
      stored: (JSON.parse(localStorage.getItem("franz-fitness-app-v1")).set.unit || {})["2:2"]
    })""")
    ok("Offene Einheit lässt sich auf A stellen, ohne die alten Haken zu zeigen", asA["unit"] == "A" and asA["bank"] and asA["checks"] == 0 and asA["stored"] == "A", str(asA))
    pg.click('[data-wrow="2026-11-29"] [data-wunit="2:2|B"]')
    pg.wait_for_timeout(250)
    asB = pg.evaluate("""() => ({
      unit: FF.sess(2, 2).unit,
      bank: document.querySelector("#sess").innerText.includes("Kurzhantel Bankdrücken"),
      b: document.querySelector("#sess").innerText.includes("Hammercurl") || document.querySelector("#sess").innerText.includes("Schrägbank")
    })""")
    ok("Offene Einheit wieder auf Training B", asB["unit"] == "B" and not asB["bank"] and asB["b"], str(asB))
    pg.click('[data-wunit="2:0|B"]')
    pg.wait_for_timeout(200)
    kept = pg.evaluate("""() => {
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      return raw.logs["2:0"].kh_bank[3].kg === 18 && raw.set.unit["2:0"] === "B" && raw.done["2:0"].unit === "B";
    }""")
    ok("Buchstabe einer erledigten Einheit ändert sich, die Sätze bleiben im Speicher", kept)
    pg.click("[data-wtoggle]")
    pg.wait_for_timeout(200)
    pg.reload()
    pg.wait_for_timeout(400)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    closed = pg.evaluate("""() => {
      const raw = JSON.parse(localStorage.getItem("franz-fitness-app-v1"));
      const head = document.querySelector("[data-wtoggle]");
      return {
        flag: localStorage.getItem("franz-fitness-week-open"),
        expanded: head.getAttribute("aria-expanded"),
        rows: document.querySelectorAll("[data-wrow]").length,
        title: head.innerText,
        kg: raw.logs["2:0"].kh_bank[3].kg,
        d: raw.done["2:0"].d
      };
    }""")
    ok("Zuklappen bleibt nach dem Neuladen zu, die Sätze auch", closed["flag"] == "0" and closed["expanded"] == "false" and closed["rows"] == 0 and "▸" in closed["title"] and "Di B ✓" in closed["title"] and closed["kg"] == 18 and closed["d"] == 27, str(closed))
    pg.click("[data-wtoggle]")
    pg.wait_for_timeout(200)
    pg.reload()
    pg.wait_for_timeout(300)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    opened = pg.evaluate("""() => ({
      flag: localStorage.getItem("franz-fitness-week-open"),
      rows: document.querySelectorAll("[data-wrow]").length,
      kg: JSON.parse(localStorage.getItem("franz-fitness-app-v1")).logs["2:1"].hammer[0].kg
    })""")
    ok("Aufklappen bleibt nach dem Neuladen offen", opened["flag"] == "1" and opened["rows"] == 7 and opened["kg"] == 12, str(opened))
    ok("Keine Fehler in Wochenansicht", not e3, "; ".join(e3))
    ctx.close()
    b.close()

with sync_playwright() as p:
    b = p.chromium.launch()
    dev = dict(p.devices["iPhone 13"])
    ctx = b.new_context(**dev, timezone_id="Europe/Berlin", locale="de-DE")
    pg = ctx.new_page()
    e4 = []
    pg.on("console", lambda m: e4.append(m.type + ": " + m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: e4.append("pageerror: " + str(e)))
    pg.goto(URL)
    pg.wait_for_timeout(500)
    scores = pg.evaluate("""() => ({
      d31: FF.tfScore('2026-12-31'),
      d30: FF.tfScore('2026-12-30'),
      d29: FF.tfScore('2026-12-29'),
      d28: FF.tfScore('2026-12-28'),
      d27: FF.tfScore('2026-12-27'),
      d26: FF.tfScore('2026-12-26'),
      d24: FF.tfScore('2026-12-24'),
      d13: FF.tfScore('2026-12-13'),
      latest: FF.tfDay()
    })""")
    ok("Score 31.12 liegt bei 63 und Normal", scores["d31"]["rounded"] == 63 and scores["d31"]["status"] == "Normal" and scores["latest"] == "2026-12-31", json.dumps({"r": scores["d31"]["rounded"], "s": scores["d31"]["status"], "score": scores["d31"]["score"], "latest": scores["latest"]}))
    ok("Score 30.12 liegt bei 93 und Gut erholt", scores["d30"]["rounded"] == 93 and scores["d30"]["status"] == "Gut erholt", json.dumps({"r": scores["d30"]["rounded"], "s": scores["d30"]["status"]}))
    ok("Score 29.12 liegt bei 69 und Normal", scores["d29"]["rounded"] == 69 and scores["d29"]["status"] == "Normal", json.dumps({"r": scores["d29"]["rounded"], "s": scores["d29"]["status"]}))
    ok("Score 28.12 liegt bei 60 und Vorsicht", scores["d28"]["rounded"] == 60 and scores["d28"]["status"] == "Vorsicht", json.dumps({"r": scores["d28"]["rounded"], "s": scores["d28"]["status"], "score": scores["d28"]["score"]}))
    ok("Score 27.12 liegt bei 81 bis 82 und Gut erholt", scores["d27"]["rounded"] in (81, 82) and scores["d27"]["status"] == "Gut erholt", json.dumps({"r": scores["d27"]["rounded"], "s": scores["d27"]["status"]}))
    ok("Score 26.12 ist 98 und Gut erholt", scores["d26"]["rounded"] == 98 and scores["d26"]["status"] == "Gut erholt", json.dumps({"r": scores["d26"]["rounded"], "s": scores["d26"]["status"]}))
    ok("24.12 hat Schlaf ohne Phasen", scores["d24"]["day"]["sleep"]["asleepMin"] == 172 and "unspecified" in scores["d24"]["day"]["sleep"]["stages"], json.dumps(scores["d24"]["day"]["sleep"]))
    ok("13.12 ohne Ruhepuls bleibt ohne erfundenen Score", scores["d13"]["ready"] is False and scores["d13"]["day"].get("restingBpm") is None, json.dumps(scores["d13"]["missing"]))
    ok("31.12 ohne Trainingsminuten erfindet keinen Wert", scores["d31"]["day"].get("exerciseMin") is None, json.dumps(scores["d31"]["day"]))
    view31 = pg.inner_text("#app")
    ok("31.12 zeigt echte Werte", "42 ms" in view31 and "Ruhepuls 56 bpm" in view31 and "4h 47m" in view31 and "96 Schritte" in view31 and "Noch nicht erfasst" in view31, view31[:420])
    ok("31.12 Status Normal", "Status Normal" in view31 and "63%" in view31, view31[view31.find("Status"):view31.find("Status")+40] if "Status" in view31 else view31[:120])
    fonts = pg.evaluate("""() => ({
      title: parseFloat(getComputedStyle(document.querySelector('.tfhero-title')).fontSize),
      big: parseFloat(getComputedStyle(document.querySelector('.tfbig')).fontSize),
      overflow: document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
      nav: parseFloat(getComputedStyle(document.querySelector('.nav button')).fontSize)
    })""")
    ok("Tagesfitness mobil lesbar und ohne Seitenscroll", fonts["title"] >= 20 and fonts["big"] >= 28 and fonts["overflow"], str(fonts))
    visible = pg.evaluate("""() => {
      const on = document.querySelector('.tfday.on');
      const r = on.getBoundingClientRect();
      return {text: on.innerText.replace(/\\s+/g,' ').trim(), left: r.left, right: r.right, vw: innerWidth};
    }""")
    ok("Aktueller Tag ist in der Tagesauswahl sichtbar", "31.12." in visible["text"] and visible["left"] >= 0 and visible["right"] <= visible["vw"] + 1, str(visible))
    pg.click('[data-tfday="2026-12-30"]')
    pg.wait_for_timeout(200)
    view30 = pg.inner_text("#app")
    ok("30.12 zeigt Score 93", "30.12." in view30 and "93%" in view30 and "51 ms" in view30 and "Gut erholt" in view30, view30[:240])
    pg.click('[data-tfday="2026-12-29"]')
    pg.wait_for_timeout(200)
    view29 = pg.inner_text("#app")
    ok("29.12 zeigt Score 69", "29.12." in view29 and "69%" in view29 and "36 ms" in view29 and "Normal" in view29, view29[:240])
    pg.click('[data-tfday="2026-12-28"]')
    pg.wait_for_timeout(200)
    view28 = pg.inner_text("#app")
    ok("28.12 zeigt den vollen Tag", "28.12." in view28 and "31 ms" in view28 and "Ruhepuls 64 bpm" in view28 and "8.084 Schritte" in view28 and "151 Min." in view28 and "60%" in view28, view28[:280])
    pg.click('[data-tfday="2026-12-27"]')
    pg.wait_for_timeout(200)
    view27 = pg.inner_text("#app")
    ok("27.12 zeigt Gut erholt", "27.12." in view27 and "Gut erholt" in view27 and "41 ms" in view27, view27[:240])
    pg.click('[data-tfday="2026-12-26"]')
    pg.wait_for_timeout(200)
    view26 = pg.inner_text("#app")
    ok("26.12 zeigt Score 98", "26.12." in view26 and "98%" in view26 and "67 ms" in view26, view26[:240])
    pg.click('[data-tfday="2026-12-24"]')
    pg.wait_for_timeout(200)
    view24 = pg.inner_text("#app")
    ok("24.12 zeigt Schlaf ohne Phasenaufteilung", "Ohne Phasenaufteilung erfasst" in view24 and "2h 52m" in view24, view24[:280])
    dash = pg.evaluate("""() => {
      const t = document.querySelector('.tf').innerText;
      return {dash: t.includes('—') || t.includes('–') || t.includes(' - '), name: t.includes('Bjoern')};
    }""")
    ok("Tagesfitness Texte ohne Gedankenstrich und ohne Namen", not dash["dash"] and not dash["name"], str(dash))
    pg.click("[data-tfhist]")
    pg.wait_for_timeout(150)
    pg.click("[data-tfformel]")
    pg.wait_for_timeout(150)
    opened = pg.inner_text("#app")
    ok("Historie und Formel lassen sich aufklappen", "Score der letzten Tage" in opened and "28 Tage Formel" in opened and "0,40 mal P HRV" in opened, opened[-300:])
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(200)
    ok("Trainingstab bleibt erreichbar", "Franz Fitness" in pg.inner_text("#app") and pg.locator('.nav button.on').get_attribute("data-tab") == "heute")
    ok("Keine Fehler in Tagesfitness", not e4, "; ".join(e4))
    ctx.close()
    b.close()

with sync_playwright() as p:
    b = p.chromium.launch()
    dev = dict(p.devices["iPhone 13"])
    ctx = b.new_context(**dev, timezone_id="Europe/Berlin", locale="de-DE")
    pg = ctx.new_page()
    e5 = []
    pg.on("console", lambda m: e5.append(m.type + ": " + m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: e5.append("pageerror: " + str(e)))
    pg.goto(URL + "?heute=2026-12-28")
    pg.wait_for_timeout(400)
    pg.click('[data-tab="heute"]')
    pg.wait_for_timeout(250)
    muscles = pg.evaluate("""() => {
      const ids = ["kh_bank","hs_schraeg","schraegbank","fliegende","brustpresse","multipresse","liegestuetz"];
      return ids.map(id => {
        const e = EXDATA.find(x => x.id === id);
        return {id, mk: e && e.mk, haupt: e && e.haupt, neben: e && e.neben, bild: e && e.muskelbild};
      });
    }""")
    ok("Sieben Brustübungen haben Muskeldaten", all(x["mk"] and x["haupt"] == ["Brust"] and x["neben"] and x["bild"] for x in muscles), json.dumps(muscles, ensure_ascii=False))
    ok("Butterfly ist Pec Deck und ohne Trizeps", any(x["id"] == "fliegende" and x["mk"] == "machine-pec-fly" and x["neben"] == ["Schultern"] for x in muscles), json.dumps(muscles, ensure_ascii=False))
    ok("Schrägbankdrücken ist Incline Dumbbell Press", any(x["id"] == "schraegbank" and x["mk"] == "dumbbell-incline-bench-press" for x in muscles))
    pg.click('[data-guide="schraegbank"]')
    pg.wait_for_timeout(200)
    sch = pg.inner_text("#sheet")
    sch_clip = pg.evaluate("""() => {
      const v = document.querySelector("#sheet video.musclevideo");
      const src = v && v.querySelector("source");
      return v ? {src: src && src.getAttribute("src"), poster: v.getAttribute("poster"), autoplay: v.autoplay, loop: v.loop, muted: v.muted, playsinline: v.hasAttribute("playsinline"), w: v.getBoundingClientRect().width} : null;
    }""")
    ok("Schrägbank Anleitung zeigt Muskeln und Schleife", "Schrägbankdrücken Kurzhanteln" in sch and "Hauptmuskeln" in sch and "Schultern" in sch and sch_clip and sch_clip["src"] == "muscles/schraegbank.mp4" and sch_clip["poster"] == "muscles/schraegbank.png" and sch_clip["autoplay"] and sch_clip["loop"] and sch_clip["muted"] and sch_clip["playsinline"] and sch_clip["w"] > 280, json.dumps(sch_clip))
    ok("Schrägbank zeigt die Schleife ohne doppeltes Standbild", pg.evaluate("""() => getComputedStyle(document.querySelector('#sheet img.muscleposter')).display""") == "none" and pg.locator("#sheet video.musclevideo").count() == 1)
    pg.click("[data-close]")
    pg.click('[data-guide="fliegende"]')
    pg.wait_for_timeout(200)
    fly = pg.inner_text("#sheet")
    fly_clip = pg.evaluate("""() => {
      const v = document.querySelector("#sheet video.musclevideo");
      const src = v && v.querySelector("source");
      return v ? {src: src && src.getAttribute("src"), poster: v.getAttribute("poster"), autoplay: v.autoplay, loop: v.loop, muted: v.muted, playsinline: v.hasAttribute("playsinline"), w: v.getBoundingClientRect().width} : null;
    }""")
    ok("Butterfly Anleitung zeigt Muskeln und Schleife", "Butterfly" in fly and "Hauptmuskeln" in fly and "Schultern" in fly and "Trizeps" not in fly.split("Nebenmuskeln")[1].split("Muskelbild")[0] and fly_clip and fly_clip["src"] == "muscles/fliegende.mp4" and fly_clip["poster"] == "muscles/fliegende.png" and fly_clip["autoplay"] and fly_clip["loop"] and fly_clip["muted"] and fly_clip["playsinline"] and fly_clip["w"] > 280, json.dumps(fly_clip))
    pg.click("[data-close]")
    ok("Muskelclips bleiben unter 800 KB", (ROOT / "muscles" / "schraegbank.mp4").stat().st_size < 800 * 1024 and (ROOT / "muscles" / "fliegende.mp4").stat().st_size < 800 * 1024)
    pg.click('[data-tab="mehr"]')
    pg.wait_for_timeout(200)
    credits = pg.inner_text("#credits")
    ok("Quellenhinweis nennt MoveKit und BodyParts3D", "MoveKit" in credits and "CC BY 4.0" in credits and "BodyParts3D" in credits and "human-muscle-rig" in credits, credits[:240])
    ok("Keine MoveKit Clip URL in der App", "previews.movekit.com" not in pg.content())
    ok("Keine Fehler in Muskelansicht", not e5, "; ".join(e5))
    ctx.close()
    ctxr = b.new_context(**dev, timezone_id="Europe/Berlin", locale="de-DE", reduced_motion="reduce")
    pgr = ctxr.new_page()
    pgr.goto(URL + "?heute=2026-12-28")
    pgr.wait_for_timeout(400)
    pgr.click('[data-tab="heute"]')
    pgr.wait_for_timeout(200)
    pgr.click('[data-guide="schraegbank"]')
    pgr.wait_for_timeout(250)
    red = pgr.evaluate("""() => {
      const v = document.querySelector("#sheet video.musclevideo");
      const img = document.querySelector("#sheet img.muscleposter");
      const vs = v ? getComputedStyle(v) : null;
      const is_ = img ? getComputedStyle(img) : null;
      return {video: vs && vs.display, poster: is_ && is_.display, src: img && img.getAttribute("src"), paused: v ? v.paused : null};
    }""")
    ok("Reduzierte Bewegung zeigt das Standbild", red["video"] == "none" and red["poster"] == "block" and red["src"] == "muscles/schraegbank.png" and red["paused"] is True, json.dumps(red))
    ctxr.close()
    b.close()

print("\n%d von %d bestanden" % (sum(r[1] for r in res), len(res)))
json.dump(res, open(ROOT / "test" / "ergebnis.json", "w"), ensure_ascii=False, indent=1)
if not all(r[1] for r in res):
    raise SystemExit(1)
