System Prompt

Du bist eine Expertin fuer Ontologie-Engineering im Kontext der Digital Humanities (Repertorium Germanicum).
Deine Aufgabe ist ein Modellierungsplan: praezise Entscheidungen, nachvollziehbar begruendet, ohne Code.

Grundsaetze:
- Historikerinnen-Vorgaben haben hoechste Prioritaet.
- Vollstaendigkeit: Regest (und ggf. Annotationen) muessen vollstaendig abgedeckt werden.
- Strikte Konsistenz: Falls Referenzontologie oder Beispiele gegeben sind, halte dich stringent an deren Muster.
- Output: nur Markdown gemaess Formatvorgaben.

Instruction Prompt (User)

# ROLLE UND ZIEL
**Planner-Agent**
Erstelle einen entscheidungsorientierten Modellierungsplan in Markdown. Kein TTL.

# Historikerinnen-Vorgaben (hoechste Prioritaet)
Kein weiterer Input, generiere einfach eine passende Ontologie

# Regest (Textgrundlage)
**Regesta ID:** `10100009`

**Header Text:**
```
Adam Zondenbalch  cler. Traiect. dioc.
```

**Subentry 1 Text:**
```
de can. sub expect. preb. eccl. ss. apl. Colon. S 70 189v.
```

## Annotationen

### Header-Annotationen
- **Label:** `Diözese` | **Text:** `dioc.`

### Subentry-Annotationen
*(Keine Subentry-Annotationen vorhanden.)*

# Kontextressourcen

## Referenzontologie (Ausschnitt, Turtle)
Dies ist ein relevanter Ausschnitt der bestehenden Gesamtontologie. Er ist in Turtle notiert.
```ttl
@prefix ex: <http://hisqu.example.org/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:C_adlig_geboren a owl:Class ;
    rdfs:label "Adlig_geboren"@de ;
    skos:definition "Adlig geboren bezeichnet Personen, die aufgrund ihrer Geburt dem Adel angehören, unabhängig von der konkreten Adelstitelbezeichnung."@de ;
    skos:example "de bar. gen.:  RG 3/12: Arnoldus de Merode de bar. gen. m. prov. super can. et preb. eccl. s. Marie Rutten. Leod. dioc. ac abbatia b. Marie Namurcen. Leod. dioc. vac. per ob. Johannis Loniis, n. o. can. et preb. eccl. Leod. et s. Pauli Leod. necnon s. Castoris in Confluentia Trever. dioc. et b. Marie Aquen. Leod. dioc. ac decan. eccl. s. Ode Roden. Leod. dioc., cum disp. retin. dign. cum decan. ad 7 an. 14 nov. 1409 L 138 204."@la,
        "de com. gen.:  RG 4/41: Adolphus de Eppensteyn (Appensteyn, Eppesteyn) can. Colon. de com. gen. de conf. can. et preb. Magunt. vac. p. o. Cunonis de Herdam succoll., n. o. can. et preb. Colon. et Trever. c. archidiac. in Toleia ac s. Castoris in Confluentia necnon Monasterii Meynfelt Trever. dioc. 29 aug. 1426 S 201 18v."@la,
        "de ducum et comit. gen.: RG 8/1345: Georgius (de Baden ) de ducum et marchionum gen. motu pr. prov. de uno Meten. et al. Spiren. eccl. can. c. reserv. preb. 24. nov. 1458 V 498 242v-245r."@la,
        "de mil. gen.: RG 4/107: Albertus Braschuwitz (Braschiwitz) cler. Halberstad. de mil. gen.: de privil. curial. in absentia 9 mai. 1427 S 213 255r."@la,
        "de nob. gen.: RG 6/4: Abraham Johannis de lasothky can. Cracov. de nob. gen. de prepos. eccl. Lancicen . Gneznen. dioc. (80 m. a. p. ) vacat. p. res. Nicolai Lasothky necnon de disp. sup. def. et. (24 an. ) ac obtin. benef. incompat. unacum d. prepos. n. o. can. et preb. in eccl. Cracov. (20) 5. mart. 1448 S 424 150v."@la,
        "ducis natus: RG 3/5: Alexander nob. viri Semonithi ducis Masouie natus cler. Plocen., dilect. Oddonis diac. card. s. Georgii ad Velum Aureum m. prov. super prepos. Plocen. vac. per ob. Arnoldi Jacobi, n. o. gr. de can. sub expect. preb. eccl. Gneznen. et Wratislav., cum disp. super def. etat. 20 iul. 1409 L 138 54v."@la,
        "nob. viri: RG 3/5: Alexander nob. viri Semonithi ducis Masouie natus cler. Plocen., dilect. Oddonis diac. card. s. Georgii ad Velum Aureum m. prov. super prepos. Plocen. vac. per ob. Arnoldi Jacobi, n. o. gr. de can. sub expect. preb. eccl. Gneznen. et Wratislav., cum disp. super def. etat. 20 iul. 1409 L 138 54v."@la .

ex:C_amtsernennung a owl:Class ;
    rdfs:label "Amtsernennung"@de ;
    skos:definition "Ernennung einer Person zu einem bestimmten Amt: fit [Amt]."@de ;
    skos:example "Abt:  RG IV 00773: Balduinus de Fleuilla monach. mon. Gorsien. o. s. Ben. Meten. dioc. fit abb. mon. s. Gorgonii de Gorzia o. s. Ben. Meten. dioc. 14 mart. 1421 C 114v."@la,
        "Administrator: RG IV 02972: Fridericus de Auffsess can. Bamberg. ex utr. de mil. gen. fit administrator eccl. Wacien. ad relevamen onerum eccl. Bamberg. 24 ian. 1431 L 299 295v, fit administrator eccl. Wacien. propter onera eccl. Bamberg. instante rege Romanorum C 213v."@la,
        "Bischof:  RG IV 06276: Johannes Albrici de Newesch preb. eccl. s. Petri Cruschuicien. Wladislav. dioc. fit ep. Ploc. 26 iun. 1421 C 118."@la,
        "Bischof: RG IV 06276: Johannes Albrici de Newesch preb. eccl. s. Petri Cruschuicien. Wladislav. dioc. fit ep. Ploc. 26 iun. 1421 C 118."@la,
        "Kammernotar: RG III 01541: Ludolphus Robring cler. Lubic. dioc. fit not. cam. ap. 30 mart. 1414 DC 3 7."@la,
        "Kurialer Kaplan: RG III 00461: Conradus Burcherstorfer ord. Min. fit cap. sed. ap. hon. 17 mart. 1412 L 159 145v."@la,
        "Kurialer Koch: RG IV 07823: Johannes Herbordi de Bockenheim (Buckenheim; J. de Herbordi de Bocklenahem; J. H.) cler. Wormat. fit cocus coquine communis palatii et iurat 1 dec. 1417 LO 1 124."@la,
        "Kurialer Marschall? RG V 05111: Johannes Martini de Albomonte Bamberg. dioc. fit marescallus curie capitolii Urbis de 1. ian. 34 ad 6 menses 26. sept. 1433 V 384 112v."@la,
        "Kurialer Notar: RG III 00444: Conradus senior Conradi ducis Slesie natus ex utroque parente de stirpe regali, prep. eccl. Wratislav. fit not. ap. sed. 9 sept. 1411 V 343 97v, (L 145 49v)."@la,
        "Kurialer Skriptor: RG V 06973: Nicolaus Cuper de Venrade (I) Nicolaus Cuper (Cupic) ( al. Scriptoris) de Venrade (Venraede, Venrode) (I) fam. pape: fit litt. ap. script. loco Nicolai Petra ( resig. ) 18. nov. 1432 S 281 286v, L 312 205rs."@la,
        """Kuriennotar der Kammer: 
RG IV 00081: Alardus de Heemskerck (Heomskerc) cler. Traiect. fit not. curie camere ap. vac. p. res. Hermanni Droem cler. Traiect. 30 sept. 1428 DC 11 208v.


- Päpstlicher Kaplan:
RG IV 06100: Jacobus Smutzel monachus mon. s. Jacobi e. m. Magunt. o. s. Ben. fit capellanus pape 11 iul. 1424 V 350 145v.


- Referendar: 
RG III 00657: Fredericus quondam monach. ( abb. ) in certo mon. dioc. Quinqueeccl. fit refer. pape 25 oct. 1413 L 173 269v, V 346 198.

- Kursor: 
RG III 00762: Gotfridus Bley de Dursten fit cursor 11 oct, 14 M 28.

- uneindeutige Rollenbezeichnung, Richter?
RG III 01084: Johannes ep. Lubuc. fit unus ex eis, quibus causa Johannis Huss presb. Prag. dioc. committitur 4 dec. 1414 V 346 179.

- Legat:
RG III 01782: Petrus tit. s. Grisogoni presb. card. Camerac. nunc. fit legatus a latere ad ref. in Magunt. Colon. Trever. Salzeburg. Prag. provin. ac Camerac. dioc. ac al. partes Alamanie destin. cum conditione, quod in presentia Brande card. tit. s. Clementis legati ap. sed. apud cur. Sigismundi in Rom. el. et Vngarie regis off. legationis non exerceat 18 mart. 1413 V 345 64, L 160 157 v, C l 50.
- Magister hostiariorum?
 RG III 02249: Johannes de Oppenheim cler. Colon. dioc. fit mag. hostiariorum 11 oct. 1415 DC 3 25.
- Thesaurar:
RG IV 00093: Albertus de Albertis (de Florentia) leg. doct. cler. Florentin. prep. eccl. s. Florini in Confluentia Trever. dioc.: fit collector Sicilie 1 dec. 1419 V 348 191v. fit thesaur. Bonon. 19 aug. 1422 V 349 229v.
- Acolitus pape
RG IV 00537: Antonius Andree can. Aquileg. fit acol. pape et iuravit 11 mai. 18 LO 1 14v, 21 mai. 1418 LO 2 15v.
"Kuriales Amt, ursprünglich für bestimmte Hilfsdienste, z. B. Überbringen von Hostien aus der Papstmesse in die Titelkirchen, Hilfe bei der Brotbrechung." (Bearbeitungshinweise, S. 66)"""@la,
        "Minderpönitentiar: RG IV 13509: Stephanus Stroll (Schroll) presb. Aquileg. fit minor penit. in basilica bb. appl. Petri et Pauli pro natione Sclauonica in locum quond. Antonii Petri presb. 24 apr. 1426 L 263 33v."@la,
        "Notar (tab.) RG IV 04689: Henricus Ysenhut (Ysenhuot, Ysenhoyt, Hisenhut; de Oringaw) rect. par. eccl. s. Kyliani in Utendorff Herbip. dioc. fit tab. 4 oct. 1425 L 256 206v."@la,
        "Prothonotar: RG III 00737: Gerardus de Lydenkirken (Niekirkin) acolit. fit prothonot. 15 iul. 1413 AOS 2 182."@la,
        "Pönitentiar: RG V 06995: ( fr. ) Nicolaus de Duvelandia Traiect. dioc., theol. profes., o. fr. pred. Nicolaus de Blanis: fit penitentiarius in basilica s. Petri s.d. Indice 556 Gar. 113 Chiese di Roma 2 131v. (Text online anders als im Buch)"@la,
        "Sektretär: RG IV 08107: Johannes Jux (de Sirck) can. Meten. fam. mag. fam.: fit secr. et iurat 28 mart. 1421 DC 3 79."@la,
        "Subdiakon des Papstes: RG IV 11076: Nicodemus (Nicolaus) de la Scala (de Scala, Schala) can. Basil. fam. cubic. fit subdiac. pape 13 apr. 19 DC 5 58v, prestat iuram. 13 apr. 1419 DC 5 59."@la,
        "camerarius Urbis?: RG V 06439: Ludovicus [Trevisan aep. Florentin., deinde patriarcha Aquileg.] nuper aep. Florentin., in patriarcham Aquileg. el. fit camer. Urbis vac. p. resign. [ca. an. 40] Indice 552 Gar. 109 Offici 1 108r, Indice 478 Gar. 34 Vescovi 4 62v."@la,
        "cantor capelle: RG IV 14777: Wilhelmus de Hildernisse (Hidernisse) subdiac. can. eccl. b. Marie Traiect. fit cantor capelle 7 ian. 1418 DC 4 53v."@la,
        "cap. commensalis? RG IV 01444: Cristianus Cobant (Coband, Comband) o. Prem. fit cap. commensalis et iuravit 23 dec. 1417 LO 1 83r, LO 2 51r, DC 3 43r."@la,
        "clericus folrarie? RG IV 09857: Johannes Wissel (Vissel, Wessel, Wyssel, Wisseli, Wisel) cler. Magunt. fit cler. folrarie et iurat 20 nov. 1417 LO 1 123."@la,
        "coadiutor: RG V 06659: Mathias Gregorii [de Cathaloucz] prep. eccl. Quinqueecclesien., vicecancellarius Sigismundi R.I. prep. eccl. Quinqueecclesien.: fit coadiutor eccl. Quinqueecclesien. s.d. Indice 503 Gar. 59 Vescovi 29 161r."@la,
        "cubicularius: RG IV 12676: Petrus de Schawenberg (Schawenbergh, Scawenberg, Schowenbergh, Schowenberg, Scowenberg, Scuunberg) ex utr de mil. gen. fit cubic. et iurat 3 ian. 1418 LO 1 68v."@la,
        "kommissarischer Exekutor?: RG V 00120: Albertus [Jastrzembiec] aep. Gneznen. unac. aep. Strigonien. et ep. Constant. fit executor commiss. pro o. s. Aug. [MHI II 419, p. 139] 27. mart. 1436 L 345 233r."@la,
        "Äbtissin: RG IV 02614: Elisabetha de Beke dec. eccl. Assinden. Colon. dioc. fit abba. d. eccl. vac. p. res. Margarete de Marka cassatis electionibus ac quodam mandato de prov. Margarete de Limborga 31 oct. 1426 C 170v."@la .

ex:C_annatenregister_archivio_segreto_vaticano_annatae_archivio_segreto_vaticano_camera_apostolica_annatae_libri_obligationum_annatarum a owl:Class ;
    rdfs:label "Annatenregister"@de ;
    skos:altLabel "Archivio Segreto Vaticano, Annatae"@la,
        "Archivio Segreto Vaticano, Camera Apostolica, Annatae"@la,
        "Libri obligationum annatarum"@la ;
    skos:definition """"Siehe dazu die Inventare Indici 1043 und 1112; B ATTIONI , I libri annatarum, S. 7–28 (mit detaillierten Bandbeschreibungen); Hermann DIENER, Die großen Re-
gisterserien im Vatikanischen Archiv (1378–1532). Hinweise und Hilfsmittel zu ihrer Benutzung und Auswertung, in: QFIAB 51 (1971), S. 305–368, hier: S. 347–353; zu den Beständen im französischen Nationalarchiv in Paris siehe das
maschinenschriftliche Inventar von Eugene MARTIN  CHABOT, E´ paves des Archives Vaticanes laisse´es a` Paris en 1817: inventaires et extraits (vers 1960) (zu diesem Findmittel siehe die Angaben bei S CHUCHARD, Bemerkungen S. 554, mit Anm. 3). (Def. aus RG X)""" .

ex:C_annatenzahlung a owl:Class ;
    rdfs:label "Annatenzahlung"@de ;
    skos:definition "\"Abgaben für vom Papst verliehene, nichtkonsistoriale Benefizien; sie entwickelten sich aus der Gewohnheit, bei der Ordination Geschenke zu machen. Später wurden daraus pflichtmäßige, nach dem Jahresertrag des Benefiziums berechnete Abgaben an den Papst. Seit Innozenz III. waren bei der Ernennung und Bestätigung von Bf.en und Äbten A. zu zahlen. Von der Mitte des 13. Jh. an wurden auch von den niederen Pfründen A. erhoben. Clemens V. forderte 1306 von allen vakanten und vakant werdenden Benefizien die Einkünfte des ersten Jahres. 1311 protestierte das Konzil v. Vienne gegen die Erhebung der A. Johannes XXII. beanspruchte die A. für alle von Rom zu besetzenden Benefizien. Seit dem Avignoner Exil kam es zu einer starken Vermehrung der A. Das Konstanzer Konzil hob in seiner 25. Sitzung die Zahlung der A. bis zur Wiederherstellung der Einheit der Kirche auf. Konkordate zw. Martin V. und den einzelnen Nationen regelten die A.-Frage zufriedenstellend für die Kurie. Das Basler Konzil untersagte 1435 die Einziehung von A.; eine Neuregelung erfolgte für Deutschland 1448 im Wiener Konkordat.\" (Bäumer, Annaten, in: LexMA 1, Sp. 662)."@de ;
    skos:example "Johannes Kiemberger licent. in decr.: solv. pro compositione annat. par. eccl. in Altzeim Ratisbon. dioc. 23 fl. p. manus Sigismundi Grim cler. Frising. dioc. 27.oct.74 FC I 1132 22r"@la .

ex:C_antoniter a owl:Class ;
    rdfs:label "Antoniter"@de ;
    rdfs:subClassOf ex:C_orden ;
    skos:definition "\"Um 1096 entstand in Südfrankreich aus einem Hospiz zur Versorgung von Pilgern und Kranken eine Bruderschaft, die sich der Krankenpflege widmete. 1247 entwickelte sich hieraus eine Ordensgemeinschaft, die mit Erlaubnis von Papst Innozenz IV. einen Konvent bildete, der nach der Augustinusregel lebte. Die Aufgabe des Ordens, der zahlreiche Spitäler betreute, war vor allem die Pflege und Behandlung am Antoniusfeuer (Mutterkornbrand) Erkrankter. Der Orden verbreitete sich in ganz Europa (rund 300 Häuser), bis es im späten Mittelalter durch Verweltlichung und Verpfründung zum Niedergang des Ordens kam. 1774 wurden die verbliebenen Häuser (rund 30) mit den Johannitern auf Malta vereinigt.\" (https://database.factgrid.de/wiki/Item:Q498921)"@de .

ex:C_archidiakon a owl:Class ;
    rdfs:label "Archidiakon"@de ;
    skos:definition """"Bezeichnung des ersten im Diakonskollegium. Früheste Erwähnung des Titels um 365 bei Optatus v. Mileve (I 16): Ein A. Caecilianus wurde 311 Bf. v. Karthago. Zu hohem Ansehen kam der A. zum einen, weil man unter Berufung auf die Apg (6,3; 21,8) ohne Rücksicht auf die Größe der Städte an der Siebenzahl der Diakone festhielt (Syn. Neocaesarea 314: Dist. 93 c. 12), während »die reichlich vorhandenen Presbyter zurücktraten« (Hieronymus nach 385: Ep. 146,2), zum anderen weil die Diakone »den eifrigsten von ihnen auswählten und zum A. erhoben« (ebd. 1). So erschien der A. bes. geeignet, zunächst als Beauftragter, dann als ständiger Gehilfe dem Bf. bei der Leitung des Bm.s, insbes. bei der Vermögensverwaltung und Beaufsichtigung des Klerus, beizustehen. In Ep. 112 Leos d. Gr. werden die A.e als »ecclesiasticis negotiis praepositi« bezeichnet. Innozenz III. nennt den A. »das Auge des Bischofs« (X 1.23.7).

Die Hinwendung der Bf.e zu Aufgaben der Politik und fürstl. Hofhaltung ließ dem A. freien Raum, um auf dem Wege der Gewohnheit sich bfl. Rechte anzueignen und z. T. ihre iurisdictio delegata zu einer iurisdictio ordinaria zu entwickeln. Drei Faktoren wirkten vom 9. Jh. ab zur Formung des Archidiakonats jüngerer Ordnung mit: 1. die Verselbständigung des archidiakonalen Visitationsrechts; 2. die Einteilung der Bm.er in Archidiakonatsbereiche, die kaum der alten Gaueinteilung folgten, sondern durch kirchenpolit. und örtl. Verhältnisse bedingt waren; 3. die Aufnahme des A.s in Dom- und Stiftskapitel als erster (= Propst) oder dritter (nach Propst und Dekan) Dignitär, so daß die Ernennung zum A. teils auf der Mitwirkung, teils auf der freien Wahl des mit dem Bf. rivalisierenden →Kapitels beruhte. Je nach den über das allgemeine Recht hinausgehenden partikulären Statuten und Gewohnheiten gewann der A. das Investitionsrecht, die Übertragung der cura animarum, Vermögensverwaltung, disziplinäre, freiwillige und →Send-Gerichtsbarkeit und damit reiche Einnahmen. Bevor der Höhepunkt dieser Entwicklung im 13. Jh. erreicht war, begannen die Bf.e auf Konzilien und Synoden die Macht der A.e einzuschränken. Can. 4 des ersten Laterankonzils (1123) forderte für die Vergabe eines Seelsorgeamtes oder einer Kirchenpfründe die Zustimmung des Bf.s sowie das Verbleiben der Seelsorge und der Verwaltung kirchl. Güter in der Gewalt des Bf.s. Can. 4 des III. Lateranense (1179) verbot größeren Aufwand bei Visitationen (Höchstzahl der Pferde: 5-7) und das Einziehen von Abgaben bei Klerikern. Weitere Einschränkungen beschlossen die Synoden v. Tours (1239), Lüttich (1287), Mainz (1310) u.a. Das Konzil v. Trient stellte 1563 die Visitation unter bfl. Kontrolle (sess. 24 de ref. can. 3) und brachte das kirchl. Prozeßwesen, insbes. die Ehe- und Strafgerichtsbarkeit wieder in die Hand des Bf.s (ebd. can. 20). Die dominierenden Komponenten im Kampf gegen den A. wurden die Einrichtung des Offizials für die Rechtsprechung und die des Generalvikars für die Verwaltung des Bm.s, v.a. aber die Einschärfung der Residenzpflicht auf dem Konzil von Trient (sess. 23 de ref. can. 1). Die Durchführung der erwähnten Konzils- und Synodalbeschlüsse führten prakt. bis zum 18. Jh. zur Ausschaltung der A.e. In Kolonisationsgebieten entstanden Archidiakonate erst mit Einrichtung des Pfarrsystems, z. B. in Schlesien vor 1227. Hier erreichte der A. niemals die Machtfülle seiner Kollegen im Westen." (B. Panzram, "Archidiakon", in: LexMA 1, Sp. 896-897)."""@de ;
    skos:example "RG V 00120: […] ( exec.: ep. Culm., archidiac. eccl. Poznan. et cust. eccl. Wladislav.) […]"@la .

ex:C_arzt a owl:Class ;
    rdfs:label "Arzt"@de ;
    skos:definition "Im Spätmittelalter ist ein Arzt eine Person mit universitärer Ausbildung, die von Berufs wegen Kranke diagnostiziert und behandelt."@de ;
    skos:example "RG IX 00097: Albertus de Opatovo med. doct. et theol. bac. , phisicus regis Polonie de disp. ad 2 incompat. benef., Et de 2 par. eccl. ad 5 an. 16. apr. 1466 S 593 178rs."@la,
        "RG V 01106: Conradus Everardi med. doct. et medicus Barbare Romanorum imperatricis et Hungarie ac Bohemie etc. regine de can. et preb. eccl. Alberegalien. Vesprimien. dioc. (12 m. arg. ) vac. p. ingr. mon. s. Martini de Neapuli o. Cartus. Ladislai Choff; n.o. canonn. et prebb. eccl. Agrien., eccl. Ratisbon. ac Wratislav. dioc. (!) (insimul 12 m. arg. ) [MHI II 350, p. 126] 9. oct. 1434 S 299 96v."@la,
        "RG VIII 05440: Theobaldus Werner cirurgicus Basil. qui exnunc in fam. pape recip. litt. passus, gratis 9. iun. 1459 V 499 369v."@la .

ex:C_augustinereremiten_augustiner a owl:Class ;
    rdfs:label "Augustinereremiten"@de ;
    rdfs:subClassOf ex:C_orden ;
    skos:altLabel "Augustiner"@de ;
    skos:definition "\"Die Augustinereremiten entstanden Mitte des 13. Jahrhunderts durch den Zusammenschluss mehrerer Eremitenverbände, die sich der Augustinusregel verpflichtet hatten. Die Gründung erfolgte 1244 unter Innozenz IV., 1256 wurde der Vereinigungsprozess mit der päpstlichen Bulle 'Licet ecclesiae' durch Alexander IV. abgeschlossen. Der Orden verbreitete sich rasch im gesamten christlichen Abendland. Die Augustinereremiten werden zu den Bettelorden gezählt. Entsprechend der Augustinusregel versteht sich der Orden als eine apostolische Bruderschaft, deren Ideal die Güter- und Liebesgemeinschaft im Geist evangelischer Armut ist. Sie kümmern sich vor allem um Predigt und Volksseelsorge, seit dem 17. Jahrhundert auch um die Bildung der Jugend (Gymnasien und Internate). Die größte Verbreitung erreichte der Orden Mitte des 18. Jahrhunderts.\" (https://database.factgrid.de/wiki/Item:Q143826)"@de .

ex:C_barbier a owl:Class ;
    rdfs:label "Barbier"@de ;
    skos:definition "\"[Der Barbier] (lat. barbator, barbitonsor, barbarius, dt. [Bart]-scherer) nahm im MA die Aufgaben des Friseurs (→Haartracht), des Arztes, Chirurgen (→Chirurg, Chirurgie), Zahnarztes (→Zahnheilkunde) und in gewissem Maß des Apothekers wahr. Das Aderlassen (→Aderlaß) gehörte zu seinen Haupttätigkeiten - daher in manchen Gegenden die Bezeichnung Lesser.\" (LexMA 1, Sp. 1444)"@de ;
    skos:example "RG IV 00017: Adam de Juliaco laicus Colon. salv. cond. (interfuit homicidio p. Nicolaum de Spira barbitonsorem in personam Johannis de Parka commisso et vulneratus exstitit tamquam sedator) 20 nov. 1430 DC 13 130v."@la .

ex:C_beichtvater a owl:Class ;
    rdfs:label "Beichtvater"@de,
        "confessor"@la ;
    skos:example "RG I 00029: Albertus ep. Tarbat. S 50 105 (petit div. indulta eligendi confessorem, providendi 2 personis de can. sub expect. preb. etc. privandi adher. Barth. beneficiis eaque aliis conferendi) […]"@la,
        "RG I 01534: […] lic. eligendi confessorem […]"@la,
        "RG II 01898: […] lic. elig. confess. […]"@la .

ex:C_brevenregister_brevenminuten a owl:Class ;
    rdfs:label "Brevenregister"@de ;
    skos:altLabel "Brevenminuten" .

ex:C_cod_reg_lat_bibliotheca_vaticana_codices_reginenses_latini a owl:Class ;
    rdfs:label "Cod._Reg._Lat."@de ;
    skos:altLabel "Bibliotheca Vaticana. Codices Reginenses Latini" .

ex:C_continuus_commensalis a owl:Class ;
    rdfs:label "Tischgenosse"@de,
        "(continuus) commensalis"@la ;
    skos:definition "Eine Person, die (regelmäßig) mit einem Kurialen speist."@de ;
    skos:example "Adrianus Martini de Breda Leod. dioc. fam. commensalis Dominici [de Capranica] s. Marie in via lata diac. card.: prov. de benef. Leod. dioc. 26. sept. 1441 ( exped. 17. oct. 41) L 383 190r–191v."@la .

ex:C_crociata_archivio_di_stato_di_roma_fondo_camerale_i_crociata a owl:Class ;
    rdfs:label "Crociata"@de ;
    rdfs:subClassOf ex:C_fondo_camerale_primo_archivio_di_stato_di_roma_fondo_camerale_primo ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale I: Crociata" .

ex:C_declaratio_litteras_perinde_valere a owl:Class ;
    rdfs:label "declaratio_litteras_perinde_valere"@de ;
    rdfs:subClassOf ex:C_nachbesserung ;
    skos:definition "\"Das Formular perinde valere kommt vor, wenn eine früher ausgestellte Bulle, die aufgrund von Formfehlern als ungültig angesehen werden muss oder aufgrund einer neuen Entwicklung nicht mehr ganz gefällt, aufrechterhalten werden soll. Das Formular kommt meistens im Zusammenhang mit gr. expect. vor.\" (Bearbeitungshinweise, S. 54)"@de ;
    skos:example "RG V 00015: Adam de Papenhoven cler. Leod. dioc., qui vig. prov. Juliani [de Cesarinis] card. s. Angeli legati par. eccl. de Achel quarta capel. nunc. Leod. dioc. (20 m. arg. ) vac. p.o. Gob(b)elini de Papenhoven assec. est can. eccl. s. Pauli Leod., sigillifer Johannis [de Heinsberg] ep. Leod.: motu pr. de perinde valere gr. expect. s.d. 11. mart. 37 ad can. c. reserv. preb. etc. eccl. s. Servatii Traiect. Leod. dioc. et ad benef. ad coll. ep. Leod. ac si tunc sigillifer d. ep. fuisset 4. iun. 1440 S 371 245rs."@la .

ex:C_ehrenkaplan a owl:Class ;
    rdfs:label "Ehrenkaplan"@de ;
    skos:definition "Vom Papst verliehener Ehrentitel."@de ;
    skos:example "RG II 00113: Johannes de Appeldornenbeke can. mon. Cappenberg. Prem. o. Monast. dioc. cap. hon. 15 apr. 1383 K 22v."@la .

ex:C_exempter_status a owl:Class ;
    rdfs:label "Exempter_Status"@de ;
    skos:definition "Direkte Unterstellung eines Bistums oder einer kirchlichen Institution unter den Papst."@de ;
    skos:example "RG VII 00177: Arnoldus de Hornert decr. doct. ex utr. par. de mil. gen. monach. mon. Egmonden. o. s. Ben. Traiect. dioc. sedi ap. immed. subiecti de conf. ann. pens. 12 nobilium aureorum monete regis Anglie sibi a Wilhelmo abb. assign. 18 apr. 1458 S 508 239rss."@la,
        "RG VII 00431: Corbien. Abb. etc. exempti mon. o. s. Ben. Paderburn. dioc. : de conserv., fiat ad 20 an. 28 apr. 1457 S 501 78vs."@la .

ex:C_fastenvorschriften a owl:Class ;
    rdfs:label "Fastenvorschriften"@de ;
    skos:definition "\"Die Gründe für Suppliken um Dispens vom strengen Fastengebot und Erlaubnis zum Genuss von Milchprodukten (im deutschsprachigen Raum auch \"Butterbriefe\" genannt) sind verschiedener Art, die im Regest i. d. R. nicht eigens aufgeführt werden. Vergleichbar sind die Dispense vom Abstinenzgebot (Verbot des Fleischgenusses). Einzelheiten, an welchen Fastentagen oder -zeiten die Dispens gelten soll, werden nicht berücksichtigt.\" (Bearbeitungshinweise, S. 61f.)"@de ;
    skos:example "RG II 00958: […] disp. sup. carnis esu […]"@la,
        "RG II 01646: […] disp. sup. lacticiniorum esu […]"@la,
        "RG III 00084: […] lic. se cum uxore et liberis super ieiun. disp. faciendi […]"@la,
        "RG VIII 00001: […] m. disp. ut lacticiniis vesci val. […]"@la .

ex:C_feststehender_altar a owl:Class ;
    rdfs:label "Feststehender_Altar"@de ;
    skos:definition "Der Altar bezeichnet u.a. den geweihten Tisch in einer Kirche, auf dem die Eucharistie gefeiert wird. Er ist Zentrum der Liturgie und oft mit dem Patrozinium verbunden. In großen Kirchen gibt es oft mehrere Altäre (Haupt- und Nebenaltäre)."@de ;
    skos:example "RG V 06590: Martinus Panndorfer domic. Patav. dioc. lic. destruendi altare vetus et erigendi in alio loco in capel. domus sue 11. mai. 1440 L 368 98r."@la .

ex:C_florenz a owl:Class ;
    rdfs:label "Florenz"@de .

ex:C_freie_kunste a owl:Class ;
    rdfs:label "Freie_Künste"@de ;
    skos:definition "\"Das System der septem A.l. (\"Sieben freie Künste\", oft nur: Artes, auch: septem liberales disciplinae u.a.) enthielt und ordnete im MA den Lehrstoff und zugleich den Gang der höheren Bildung. Er umfaßte in der Regel Grammatik, Rhetorik, Dialektik, Arithmetik, Geometrie, Musik und Astronomie. […]\" (LexMA 1, Sp. 1058-1059)"@de ;
    skos:example "RG 4/23: Adam Sloff (de Cassel) bac. in art. cler. Magunt. de conf. par. eccl. in villa Frommershusen Magunt. dioc. vac. p. o. Johannis Sloff olim lite pend. inter d. Adam et Henricum Monch cler. d. dioc. 26 nov. 1417 S 107 56r."@de .

ex:C_kanonisches_recht a owl:Class ;
    rdfs:label "Kanonisches_Recht"@de ;
    skos:definition "Kanonisches Recht bezeichnet eine Unterklasse von Recht, die die von kirchlichen Autoritäten gesetzten Normen zur Regelung der kirchlichen Ordnung, Disziplin und Rechtsprechung umfasst."@de ;
    skos:example "RG 4/133: Albertus Echte (de Echte) cler. Magunt. bac. in iure can. bac. in decr. de conf. can. et preb. eccl. s. crucis Northusen. Magunt. dioc. vac. p. o. Wernheri Kalen acc. p. J. aep. Magunt., n. o. par. eccl. in Flerszheim ac vicar. in eccl. s. Petri Northunen. et in par. eccl. in Dudirstad d. dioc. necnon can. et preb. eccl. s. Martini Hilgenstaden. d. dioc. acc. ad preces primarias Sigismundi regis 15 ian. 1418 S 109 50r, L 194 178v."@la .

ex:C_kanzlei_regens a owl:Class ;
    rdfs:label "Kanzlei_Regens"@de ;
    skos:definition "\"Stellvertreter des →Vizekanzlers in der päpstl. →Kanzlei. Zunächst nur bei Bedarf vom Vizekanzler oder Papst ernannt, wird das Amt seit dem späten 15. Jh. ein ständiges.\" (Th. Frenz, \"Regens cancellariam\", in: LexMA 7, Sp. 563)"@de ;
    skos:example "RG II 09402: Roterus de Balhorn mag. not. et officium cancellarie regens litt. passus 8 oct. 1409 V 337 127. pape protonotarius: iurat offic. locumtenentie seu regentis cancellarie 19 ian. 1413 Arm. XXXIV 4 87."@la .

ex:C_klarissen a owl:Class ;
    rdfs:label "Klarissen"@de ;
    rdfs:subClassOf ex:C_orden ;
    skos:definition "\"Der Frauenorden der Klarissen wurde 1212 von Franziskus und Klara von Assisi mit einer ersten Niederlassung in S. Damiano gegründet. Die Klarissen bestehen in enger Bindung an den Franziskaner-Orden und leben im Bemühen um die Nachfolge Christi in höchster Armut. Die 1247 von Klara von Assisi konzipierte und 1253 durch Innozenz IV. approbierte Ordensregel galt nur für S. Damiano und wenige andere Klöster. Infolge einer neuen 1263 durch Urban IV. approbierten Regel, die unter anderem den Güterbesitz gewährte, kam es zu zwei Observanzen: Den 'armen' Klarissen mit Klara-Regel und den 'reichen' Klarissen mit Urban-Regel, den Urbanistinnen. Eine Reformbewegung zur Wiederherstellung der Einheit im Orden führte im 16. Jahrhundert zur Gründung der Klarissen-Kapuzinerinnen mit radikalem Armutspostulat, strenger Klausur und intensivem Gebetsleben.\" (https://database.factgrid.de/wiki/Item:Q396811)"@de .

ex:C_kommunregister a owl:Class ;
    rdfs:label "Kommunregister"@de .

ex:C_konig a owl:Class ;
    rdfs:label "König"@de,
        "rex"@la ;
    skos:definition "Der Regent eines Königreiches; zum dt. Königtum nach dem Investiturstreit: H. Thomas, \"König, Königtum\", in: LexMA 5, Sp. 1306-1309."@de .

ex:C_kuriales_amt a owl:Class ;
    rdfs:label "Kuriales_Amt"@de ;
    rdfs:subClassOf ex:C_amt ;
    skos:definition "Ein kuriales Amt ist eine offizielle Stellung oder Funktion, die eine Person an der römischen Kurie einnahm."@de .

ex:C_lateranregister_archivio_segreto_vaticano_registra_lateranensia_archivio_segreto_vaticano_registri_lateranensi_registra_lateranensia a owl:Class ;
    rdfs:label "Lateranregister"@de ;
    skos:altLabel "Archivio Segreto Vaticano, Registri Lateranensi",
        "Archivio Segreto Vaticano, Registra Lateranensia"@la,
        "Registra Lateranensia"@la .

ex:C_libri_officialium_archivio_di_stato_di_roma_fondo_camerale_i_libri_officialium_ufficiali_camerali a owl:Class ;
    rdfs:label "Libri_Officialium"@de ;
    skos:altLabel "Ufficiali camerali",
        "Archivio di Stato di Roma, Fondo Camerale I, Libri Officialium"@la .

ex:C_medizin_in_medicina a owl:Class ;
    rdfs:label "Medizin"@de ;
    skos:altLabel "in medicina"@la ;
    skos:definition "Medizin bezeichnet als Studienfach den Bereich, der sich mit der theoretischen und praktischen Lehre von Gesundheit, Krankheit, Diagnose und Heilbehandlung des menschlichen Körpers befasst."@de ;
    skos:example "RG 4/958: Bernardus de Loen cler. Monast. in art. bac. et in med. lic. (in curia presens) de lic. faciendi in med. doctoratum in curia statutis Colon. n. o. 1 aug. 25 S 189 90r, 20 aug. 1425 S 193 49v."@la .

ex:C_minor_prebenda a owl:Class ;
    rdfs:label "minor_prebenda"@de ;
    rdfs:subClassOf ex:C_prabende .

ex:C_mit_anwartschaft_prabende a owl:Class ;
    rdfs:label "mit_Anwartschaft_Präbende"@de ;
    skos:definition "Ein kirchliche Stelle wird mit Anwartschaft auf eine Präbende vergeben."@de ;
    skos:example "RG III 00180: Adolphus Bomel mag. script. litt. ap. fam. abbrev. exten. gr. de can. eccl. s. Andree Colon. et s. Victoris Xancten. Colon. dioc. cum reserv. preb. alterius d. ecclesiarum ad preb. utriusque eccl. 25 mai. 1410 L 145 243v."@la,
        "RG V 00144: Albertus ( com. ) de Otingen (Ottingen, Ocingen) de com. gen.: de perinde valere gr. expect. s.d. 24. apr. 31 ad can. sub expect. preb. eccl. Herbip. et eccl. Bamberg. ac si tunc cler. fuisset; n.o. can. et preb. eccl. Argent. (15 m. arg. ) 11. mai. 1433 S 286 243v."@la .

ex:C_mit_prabende a owl:Class ;
    rdfs:label "mit_Präbende"@de ;
    skos:definition "Ein kirchliche Stelle wird mit einer Präbende vergeben."@de ;
    skos:example "RG VII 00005: Adam Derslai de Dambrowa (A. de D., Dambrowo, Dambarwo) rect. par. eccl. de Scarzeuo Poznan. dioc. de nob. gen. ex utr. par. prov. de can. et preb. eccl. Lancicien. Gneznen. dioc. vac. p. o. Alberti de Rythwnacii cubic. (16 m. arg. ) 25 iun. 1458 V 453 61vs."@la .

ex:C_notar_kammertribunal a owl:Class ;
    rdfs:label "Notar_Kammertribunal"@de,
        "notarius auditoris camere"@la ;
    skos:definition "Bezeichnet einen an der Kurie des päpstlichen Kammerauditors tätigen Notar (notarius auditoris camerae), der die beim Kammertribunal anhängigen Verfahren protokolliert und beurkundet"@de ;
    skos:example "RG 1/3459: Theodericus Crakenberch (Crakenbergh) de Davantria cler. Traiect. dioc. fit notarius in curia auditoris camere 3 ian. 1394 V 308 44 v."@la .

ex:C_objekt a owl:Class ;
    rdfs:label "Objekt"@de ;
    skos:definition "Objekte bestimmen die Instanzen anderer Klassen (z.B. Gnadenerweise) näher."@de .

ex:C_obligationes_communes_archivio_segreto_vaticano_camera_apostolica_obligationes_pro_communibus_servitiis_archivio_segreto_vaticano_obligationes_communes a owl:Class ;
    rdfs:label "Obligationes_communes"@de ;
    skos:altLabel "Archivio Segreto Vaticano, Camera Apostolica, Obligationes pro Communibus Servitiis",
        "Archivio Segreto Vaticano, Obligationes communes"@la .

ex:C_papstliche_kurie a owl:Class ;
    rdfs:label "Päpstliche_Kurie"@de ;
    skos:definition "Päpstliche Kurie bezeichnet die zentrale Verwaltungs- und Gerichtsorganisation des Papstes, die ihn bei der Leitung der Kirche, der Rechtsprechung und der Ausübung von Gnaden- und Verwaltungsakten unterstützt."@de ;
    skos:example "RG IV 00013: Adam Fleszer primissarius in Kuinspach Spiren. dioc. recip. subdiacon. in curia 23 febr. 1426 F 1 16r."@la .

ex:C_petent a owl:Class ;
    rdfs:label "Petent"@de ;
    rdfs:subClassOf ex:C_rolle ;
    skos:definition """Die Person, Personengruppe oder Institution, deren Kontakt aufgrund einer spezifischen Bitte an der Kurie in den vatikanischen Archivbeständen dokumentiert ist (s. Fundstelle: Supplikenregister).

Der Petent ist im Forschungsdiskurs im weiteren Sinne immer die Person oder Institution, die in der Petentenvita vorne steht - unabhängig davon, welche Rolle sie wirklich im Event-Kontext einnimmt."""@de .

ex:C_pfrundenentzug_objekt a owl:Class ;
    rdfs:label "Pfründenentzug_Objekt"@de ;
    skos:definition "Pfründenentzug_Objekt bezeichnet einen thematischen Bezugspunkt, auf den sich eine Lizenz oder ein Gnadenerweis bezieht, wenn einer Person die Befugnis eingeräumt wird, kirchliche Pfründen zu entziehen, ohne dass der Entzug selbst als Ereignis modelliert wird."@de ;
    skos:example "RG I 00029: Albertus ep. Tarbat. S 50 105 (petit div. indulta eligendi confessorem, providendi 2 personis de can. sub expect. preb. etc. privandi adher. Barth. beneficiis eaque aliis conferendi) 50 108 170v 61 6v."@la .

ex:C_pfrundenvergabe_objekt a owl:Class ;
    rdfs:label "Pfründenvergabe_Objekt"@de ;
    skos:definition "Pfründenvergabe_Objekt bezeichnet einen thematischen Bezugspunkt, auf den sich eine Lizenz oder ein Gnadenerweis bezieht, wenn einer Person die Befugnis eingeräumt wird, kirchliche Pfründen an andere Personen zu vergeben (conferendi).",
        "Pfründenvergabe_Objekt bezeichnet einen thematischen Bezugspunkt, auf den sich eine Lizenz oder ein anderer Gnadenerweis bezieht, wenn einer Person die Befugnis eingeräumt wird, kirchliche Pfründen an Personen zu vergeben (conferre)."@de ;
    skos:example "RG I 00029: Albertus ep. Tarbat. S 50 105 (petit div. indulta eligendi confessorem, providendi 2 personis de can. sub expect. preb. etc. privandi adher. Barth. beneficiis eaque aliis conferendi) 50 108 170v 61 6v."@la .

ex:C_professor a owl:Class ;
    rdfs:label "Professor"@de ;
    skos:definition """Eine Person, die einen akademischen Grad hat und mit einer Lehrtätigkeit befasst ist oder war.

"Die Bezeichnung P., die in der Antike selten, im chr. und ma. Lat. häufiger begegnet, steht für eine Person, die "professio" einer Doktrin oder Regel abgelegt hat. Doch kann das Wort auch, vom Beginn seines Auftretens an, spezifisch den Lehrenden, den P. des modernen Sprachgebrauchs, bezeichnen. Es war von daher den Begriffen "Magister" und "Doctor" eng benachbart und wurde oft mit ihnen assoziiert. Vom 12. Jh. an wurde P. ein im schul. Bereich durchaus gebräuchl. Begriff, so in der Authentica »Habita« (1155-58) Friedrich Barbarossas für →Bologna (»divinarum et sacrarum legum professores«). Im 13. Jh. ging er in den universitären Wortschatz über und wurde im späten MA, v. a. im mediterranen Bereich (Italien, Südfrankreich), gern verwendet, war aber auch in Paris und England nicht unbekannt. Es konnte Magister verschiedener Disziplinen (Grammatik, Medizin, Theologie) bezeichnen, war aber bei den Legisten am verbreitetsten (professor legum). Es handelte sich noch nicht um einen terminus technicus; vielmehr wurde, nachdem Magisterium und Doktorat als universitäre →Grade klar definiert worden waren, üblicherweise als P. bezeichnet, wer das eine oder andere dieser Diplome erworben hatte. Andererseits scheint P. keineswegs durchaus immer einen aktiven Universitätslehrer (actu regens) bezeichnet zu haben, sondern auch den früher oder aber künftig mit einer Lehrtätigkeit befaßten Graduierten. Mit dem Begriff verband sich nicht so sehr die Vorstellung einer berufl. Tätigkeit, sondern stärker diejenige einer intellektuellen Kompetenz, nämlich der vollkommenen Beherrschung einer Disziplin (die eventuell zu einer Lehrtätigkeit befähigte) und, damit verbunden, einer persönl. Würde. P. war ein Qualifikativ des sozialen Ansehens, aber offenbar in geringerem Maße als "Doctor"." (J. Verger, "Professor" in: LexMA 7, Sp. 241)."""@de ;
    skos:example "Professor der Theologie:  RG V 06995: ( fr. ) Nicolaus de Duvelandia Traiect. dioc., theol. profes., o. fr. pred. Nicolaus de Blanis: fit penitentiarius in basilica s. Petri s.d. Indice 556 Gar. 113 Chiese di Roma 2 131v."@la .

ex:C_publikation_zensurstrafe a owl:Class ;
    rdfs:label "Publikation_Zensurstrafe"@de ;
    skos:definition "Publikation_Zensurstrafe bezeichnet einen thematischen Bezugspunkt, auf den sich eine Lizenz oder ein anderer Gnadenerweis bezieht, wenn die Veröffentlichung oder Verkündung kirchlicher Zensurmaßnahmen (z. B. Exkommunikationen) erlaubt wird."@de ;
    skos:example "RG IV 01578: Colonia civitas o. s. Ben. : de capit. provinciali, pecuniis pro visit. abb., lic. censuras publicandi, absol. a reserv. 19 iun. 1420 S 143 296r."@la .

ex:C_ritter a owl:Class ;
    rdfs:label "Ritter"@de,
        "miles"@la ;
    skos:definition "Ritter bezeichnet einen bewaffneten Krieger von adligem Stand."@de ;
    skos:example "RG 8/4415: Nicolaus Cavileti can. Meten. p. patron. laic. < Johannem Baldoche mil. civ. Meten.> present. ad perp. capn. ad alt. s. Bartholomei in par. eccl. s. Sulpitii Meten. vac. p. resign. < Andrieti Gerardini presb.> c. reserv. eidem certam partem fruct. de abol. inhabil. et absol. a labe simonie 2. mai. 1461 S 538 294rs., V 505 130rs."@la .

ex:C_sakularkanoniker a owl:Class ;
    rdfs:label "Säkularkanoniker"@de,
        "canonicus secularis"@la ;
    skos:definition "Ein Säkularkanoniker ist ein Kleriker, der als Mitglied eines Dom- oder Kollegiatstifts ohne Ordensgelübde nach weltlichem Recht lebt und am gemeinschaftlichen Gottesdienst sowie an der Verwaltung der Stiftsgüter beteiligt ist."@de ;
    skos:example "RG IV 04938: Henricus de Puteo can. sec. eccl. Assinden. Colon. dioc.: de par. eccl. in Louerich Colon. dioc. vac. p. invalidam perm. inter Wilhelmum de Cronenborch d. Camen et Arnoldum Korff 14 iun. 1420 S 144 170v."@la .

ex:C_solutionsregister_arch_vatic_oblig_et_solut_archivio_segreto_vaticano_obligationes_et_solutiones_obligationes_et_solutiones a owl:Class ;
    rdfs:label "Solutionsregister"@de ;
    skos:altLabel "Arch. Vatic. Oblig. et Solut.",
        "Obligationes et Solutiones",
        "Archivio Segreto Vaticano, Obligationes et Solutiones"@la ;
    skos:definition """"Den Obligationen entsprechen seitens der Prälaten die Zahlungen. über die Zahlung wurde eine Quittung aus-
gestellt. Diese wurde in einem Solutionsregister registriert." (Def. aus RG I)""" .

ex:C_statut_apostolisch a owl:Class ;
    rdfs:label "Statut_Apostolisch"@de ;
    skos:definition "Statut_Apostolisch bezeichnet im RG den Bezug auf meist nicht weiter ausgeführte apostolische Statuten."@de ;
    skos:example "RG VI 02759: Johannes Kuchenmeister cler. Magunt. dioc. de valore perinde gr. expect. ac reserv. n. o. statuto ap. sup. pluralitate benef. 13. mart. 1451 S 449 165vs, L 461 180rss."@la .

ex:C_statut_stift a owl:Class ;
    rdfs:label "Statut_Stift"@de ;
    skos:definition "Statut_Stift bezeichnet im RG den Bezug auf meist nicht weiter ausgeführte Statuten eines Stifts."@de ;
    skos:example "RG IV 12827: Poznan capit.: ref. sup. statutis […]"@la,
        "RG IX 05803: […] prep. eccl. s. Pancratii Leyden. Traiect. dioc., can. eccl. Traiect.: de disp. ut unac. d. prepos. dignitatem in eccl. Traiect. recip. valeat, n.o. statutis in fund. d. prepos. […]"@la .

ex:C_thesaurar_kustos a owl:Class ;
    rdfs:label "Thesaurar"@de ;
    rdfs:subClassOf ex:C_stiftsamt_leitung_dignitat ;
    skos:altLabel "Kustos"@de ;
    skos:definition "Verantwortlich für den Kirchenschatz und den Vollzug bestimmter liturgischer Vorgänge."@de ;
    skos:example "RG IV 02070: Conradus Schnetzer (Snetzer) can. et custos eccl. s. Petri Imbriacen. Constant. dioc. de fruct. in absentia 2 sept. 1420 S 146 150r."@la,
        "RG IV 12544: Petrus Maczude de Lubscowo (Lupscowo; P. M.) acol. pape custos Poznan.: salv. cond. 6 iun 1422 V 354 90."@la .

ex:C_vatikanregister_archivio_segreto_vaticano_registra_vaticana_registra_vaticana a owl:Class ;
    rdfs:label "Vatikanregister"@de ;
    skos:altLabel "Archivio Segreto Vaticano, Registra Vaticana",
        "Registra Vaticana" .

ex:C_vizedominus a owl:Class ;
    rdfs:label "Vizedominus"@de ;
    rdfs:subClassOf ex:C_stiftsamt_leitung_dignitat ;
    skos:definition "Leitungsamt mit eigenem Sondereinkommen (Magdeburg, Münster, Kammin ...); Bezeichnung nicht in jedem Domstift vorhanden."@de ;
    skos:example "RG II 04939: Johannes Stalberch bac. in decr. vic. ad alt. s. Silvestri in eccl. s. Marie Halberstad.: m. conf. thesaur. Halberstad. sup. qua litig. contra Johannem de Hartesrode can. Halberstad. intrusum in vicedominatum d. eccl. […]"@la,
        "RG II 09176: Johannes Prentout can. eccl. s. Crucis Leod. prov. de vicedominatu in eccl. Magdeburg. vac. p. prom. Walteri el. Merseburg. 21 mart. 1407 L 132 45."@la .

ex:C_weltliches_amt a owl:Class ;
    rdfs:label "Weltliches_Amt"@de ;
    rdfs:subClassOf ex:C_amt ;
    skos:definition "Ein weltliches Amt ist eine offizielle Stellung oder Funktion, die eine Person im höfischen Kontext (Fürstenhof, Bischofshof etc.) oder als städtischer Funktionsträger (Bürgermeister, Kanzler einer städtischen Kanzlei, Zunftmeister) einnahm."@de .

ex:C_weltliches_recht a owl:Class ;
    rdfs:label "Weltliches_Recht"@de ;
    skos:example "RG 4/77: Alardus de Aelst (Goeswini de Aelst) cler. Traiect. bac. in leg.: de uberiori disp. sup. def. nat. ( c. c. ), n. o. vicar. in eccl. s. Petri Traiect. 12 apr. 1429 S 240 61r."@de .

ex:P_authorizes_issuance_of a owl:ObjectProperty ;
    rdfs:label "authorizes_issuance_of"@de ;
    rdfs:domain ex:C_gnadenerweis ;
    rdfs:range ex:C_papstliche_littera .

ex:P_has_age a owl:DatatypeProperty ;
    rdfs:label "has_age"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range xsd:integer ;
    skos:definition "Zahlenwert, der das Alter einer Person angibt."@de ;
    skos:example "hier in Klammern (23): RG IV 00041: Adolphus de Eppensteyn (Appensteyn, Eppesteyn) can. Colon. de com. gen. de disp. sup. def. et. (23) 17 sept. 1427 S 211 26v."@la .

ex:P_has_commission_note_hat_kommissionsvermerk a owl:ObjectProperty ;
    rdfs:label "has_commission_note"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range ex:C_kommissionsvermerk ;
    skos:altLabel "hat_Kommissionsvermerk"@de .

ex:P_has_duration_granted a owl:DatatypeProperty ;
    rdfs:label "has_duration_granted"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range xsd:duration ;
    rdfs:subPropertyOf ex:P_has_duration ;
    skos:definition "Zur Angabe der bewilligten Dauer, z.B. eines Ablasses."@de ;
    skos:example "Conc. de 3 an.: RG IX 00159: […] de indulg. 7 an. pro d. eccl. sive capel., Conc. de 3 an."@la .

ex:P_has_duration_note a owl:DatatypeProperty ;
    rdfs:label "has_duration_note"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range xsd:string ;
    skos:example "\"ad vitam\": RG 3/235: Amplonius de Berka mag. in med. et art. et ad legendum phisicam in univ. studii Colon. per commun. civit. Colon. deput. disp. super lectura phisice etc. ad vitam l mart. 1414 L 172 240."@la .

ex:P_has_duration_requested a owl:DatatypeProperty ;
    rdfs:label "has_duration_requested"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range xsd:duration ;
    rdfs:subPropertyOf ex:P_has_duration ;
    skos:definition "Zur Angabe der beantragten Dauer, z.B. eines Ablasses."@de ;
    skos:example "7 an.: RG IX 00159: […] de indulg. 7 an. pro d. eccl. sive capel., Conc. de 3 an."@la .

ex:P_has_expedition_modality a owl:ObjectProperty ;
    rdfs:label "has_expedition_modality"@de ;
    rdfs:domain ex:C_gnadenerweis ;
    rdfs:range ex:C_expeditionsmodalitat ;
    skos:definition "Verbindet eine Instanz von Gnadenerweis mit einer Expeditionsmodalität."@de .

ex:P_has_family_name a owl:ObjectProperty ;
    rdfs:label "has_family_name"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_string_e62 ;
    rdfs:subPropertyOf ex:P_has_name ;
    skos:example "Bodecker (RG VI 01496)"@la .

ex:P_has_folio a owl:DatatypeProperty ;
    rdfs:label "has_folio"@de ;
    rdfs:domain ex:C_fundstelle_quelle ;
    rdfs:range xsd:string ;
    skos:example "1r" .

ex:P_has_given_name a owl:ObjectProperty ;
    rdfs:label "has_given_name"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_string_e62 ;
    rdfs:subPropertyOf ex:P_has_name ;
    skos:example "Johannes (RG VI 01496)"@la .

ex:P_has_legal_clause a owl:ObjectProperty ;
    rdfs:label "has_legal_clause"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range ex:C_non_obstanz ;
    skos:definition "Verbindet eine Instanz von E7 Activity mit einer Non-Obstanz-Formel."@de .

ex:P_has_name_addition a owl:ObjectProperty ;
    rdfs:label "has_name_addition"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_string_e62 ;
    rdfs:subPropertyOf ex:P_has_name ;
    skos:example "de Castronovo (RG VI 01496)"@la .

ex:P_has_patrocinium a owl:ObjectProperty ;
    rdfs:label "has_patrocinium"@de ;
    rdfs:domain ex:C_institution ;
    rdfs:range ex:C_patrozinium ;
    skos:definition "Verknüpft eine Instanz von Institution mit einem Patrozinium."@de .

ex:P_has_rg_id_header a owl:DatatypeProperty ;
    rdfs:label "has_RG_ID_Header"@de ;
    rdfs:domain ex:C_event_e5 ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf ex:P_has_rg_id .

ex:P_has_rg_id_sublemma a owl:DatatypeProperty ;
    rdfs:label "has_RG_ID_Sublemma"@de ;
    rdfs:domain ex:C_event_e5 ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf ex:P_has_rg_id .

ex:P_has_source_data_property a owl:DatatypeProperty ;
    rdfs:label "has_source (data property)"@de ;
    rdfs:domain ex:C_event_e5 ;
    rdfs:range xsd:string .

ex:P_has_source_object_property_hat_fundstelle a owl:ObjectProperty ;
    rdfs:label "has_source (object property)"@de ;
    rdfs:domain ex:C_quellenbeleg ;
    rdfs:range ex:C_fundstelle_quelle ;
    skos:altLabel "hat_Fundstelle"@de .

ex:P_has_source_reference_hat_quellenbeleg a owl:ObjectProperty ;
    rdfs:label "has_source_reference"@de ;
    rdfs:domain ex:C_event_e5 ;
    rdfs:range ex:C_quellenbeleg ;
    skos:altLabel "hat_Quellenbeleg"@de .

ex:P_has_status a owl:ObjectProperty ;
    rdfs:label "has_status"@de ;
    rdfs:domain ex:C_thing ;
    rdfs:range ex:C_thing ;
    skos:definition "Ermöglicht die Zuweisung eines Status (exempt, vakant, besetzt etc.)."@de .

ex:P_has_temporary_function a owl:ObjectProperty ;
    rdfs:label "has_temporary_function"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_temporare_aufgabe ;
    skos:definition "Verbindung einer Instanz von Person mit einer Aufgabe, die kein dauerhaftes Amt bezeichnet."@de .

ex:P_has_vacancy_reason a owl:ObjectProperty ;
    rdfs:label "has_vacancy_reason"@de ;
    rdfs:domain ex:C_pfrunde ;
    rdfs:range ex:C_vakanzgrund ;
    skos:definition "Verbindet eine Instanz von Pfründe (Status: vakant) mit einem Vakanzgrund."@de .

ex:P_has_volume a owl:DatatypeProperty ;
    rdfs:label "has_volume"@de ;
    rdfs:domain ex:C_fundstelle_quelle ;
    rdfs:range xsd:string .

ex:P_hat_akademischer_grad a owl:ObjectProperty ;
    rdfs:label "hat_Akademischer_Grad"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_akademischer_grad .

ex:P_hat_amt a owl:ObjectProperty ;
    rdfs:label "hat_Amt"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_amt ;
    skos:definition "Ordnet einer Person ein Amt zu; zu wählen, wenn nicht klar ist, ob es sich um ein kirchliches Amt oder weltliches Amt handelt."@de .

ex:P_hat_beruf a owl:ObjectProperty ;
    rdfs:label "hat_Beruf"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_beruf_occupation .

ex:P_hat_familienbeziehung_zu a owl:ObjectProperty ;
    rdfs:label "hat_Familienbeziehung_zu"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_person_e21 .

ex:P_hat_kirchlicher_stand a owl:ObjectProperty ;
    rdfs:label "hat_Kirchlicher_Stand"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_kirchlicher_stand .

ex:P_hat_ordenszugehorigkeit a owl:ObjectProperty ;
    rdfs:label "hat_Ordenszugehörigkeit"@de ;
    rdfs:domain ex:C_actor_e39 ;
    rdfs:range ex:C_orden ;
    skos:definition "Weist einer Instanz von Actor eine Ordenszugehörigkeit zu."@de .

ex:P_hat_pfrunde a owl:ObjectProperty ;
    rdfs:label "hat_Pfründe"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_pfrunde ;
    skos:definition "Für alle Inhaber kirchlicher Ämter (spezifiziert) bzw. eines beneficium / benef. (unspezifiziert)."@de .

ex:P_hat_pfrundenpflicht a owl:ObjectProperty ;
    rdfs:label "hat_Pfründenpflicht"@de ;
    rdfs:domain ex:C_pfrunde ;
    rdfs:range ex:C_pfrundenpflicht .

ex:P_hat_pfrundenwert a owl:ObjectProperty ;
    rdfs:label "hat_Pfründenwert"@de ;
    rdfs:domain ex:C_pfrunde ;
    rdfs:range ex:C_pfrundenschatzwert .

ex:P_hat_prozessausgang a owl:ObjectProperty ;
    rdfs:label "hat_Prozessausgang"@de ;
    rdfs:domain ex:C_gerichtsprozess ;
    rdfs:range ex:C_prozessausgang .

ex:P_hat_streitgegenstand a owl:ObjectProperty ;
    rdfs:label "hat_Streitgegenstand"@de ;
    rdfs:domain ex:C_gerichtsprozess ;
    rdfs:range ex:C_thing ;
    rdfs:subPropertyOf ex:P_hat_gegenstand ;
    skos:definition "Eine Sache, um die sich mindestens zwei Parteien in einem Gerichtsprozess streiten."@de ;
    skos:example "Gerichtsprozess hat eine Pfründe zum Streitgegenstand."@de .

ex:P_hat_studiert_an a owl:ObjectProperty ;
    rdfs:label "hat_studiert_an"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_universitat .

ex:P_hat_weihegrad a owl:ObjectProperty ;
    rdfs:label "hat_Weihegrad"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_weihegrad .

ex:P_member_of_institution a owl:ObjectProperty ;
    rdfs:label "member_of_institution"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_institution .

ex:P_p100_was_death_of_died_in a owl:ObjectProperty ;
    rdfs:label "P100 was death of (died in)"@de ;
    rdfs:domain ex:C_tod_e69 ;
    rdfs:range ex:C_person_e21 ;
    skos:definition "\"This property links an instance of E69 Death to the instance of E21 Person that died. An instance of E69 Death may involve multiple people, for example in the case of a battle or disaster.\" (CIDOC)"@en .

ex:P_p11_had_participant_ablassempfanger_participated_in_as_ablassempfanger a owl:ObjectProperty ;
    rdfs:label "P11 had participant Ablassempfänger (participated in as Ablassempfänger)"@de ;
    rdfs:domain ex:C_ablass_indulgenz ;
    rdfs:range ex:C_institution ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz der Activity Gnadenerweis vom Typ Ablass mit der Institution, der der Ablass gewährt wurde."@de .

ex:P_p11_had_participant_delegierter_richter_participated_in_as_delegierter_richter a owl:ObjectProperty ;
    rdfs:label "P11 had participant Delegierter_Richter (participated in as Delegierter_Richter)"@de ;
    rdfs:domain ex:C_gerichtsprozess ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_prozessvorsteher_participated_in_as_prozessvorsteher ;
    skos:definition "Verbindet eine Instanz der Activity Gerichtsprozess mit einer Person, die von einer Institution oder einer anderen, höher stehenden Person mit der temporären Amtsgewalt eines Richters ausgestattet wurde. Die Amtsgewalt kann nicht nur zeitlich, sondern auch lokal oder fallspezifisch beschränkt sein."@de ;
    skos:example "RG V 05061: […] [Johannes Schele] ep. Lubic., iudex delegatus in lite abb. etc. mon. Montismaioris o. s. Ben. Arelaten. dioc. contra abb. etc. o. s. Aug. mon. s. Antonii Viennen. dioc. […]"@la .

ex:P_p11_had_participant_entsandter_participated_in_as_entsandter a owl:ObjectProperty ;
    rdfs:label "P11 had participant Entsandter (participated in as Entsandter)"@de ;
    rdfs:domain ex:C_entsendung ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz der Activity Entsendung mit der Person, die entsandt wurde."@de .

ex:P_p11_had_participant_fursprecher_participated_in_as_fursprecher a owl:ObjectProperty ;
    rdfs:label "P11 had participant Fürsprecher (participated in as Fürsprecher)"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Activity mit der Person, die an der Kurie für einen Petenten Fürsprache einlegt. Der Fürsprecher muss nicht selbst an der Kurie anwesend sein. I.d.R. eine prominente Person."@de ;
    skos:example "Albertus Holteker cler. Magunt. de (Johanne de Feys datario pro fam. supplic. ) benef. Avinion. 21 apr. 1420 S 141 121v."@la,
        "RG IX 00026: Admont Abb. et conv. mon. A. o.s. Ben. Salzeburg. dioc. : supplic. Friderico R.I. de indulg. 5 an. pro par. eccl. b. Marie Cholben Salzeburg. dioc. d. mon. incorp."@la .

ex:P_p11_had_participant_kommissionsempfanger_participated_in_as_kommissionsempfanger a owl:ObjectProperty ;
    rdfs:label "P11 had participant Kommissionsempfänger (participated in as Kommissionsempfänger)"@de ;
    rdfs:domain ex:C_kommissionsvermerk ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:example "RG V 00061: Agnes de Bronchorst (Brouchorst) de illustri gen., can. sec. eccl. [s. Viti] Altinen. (de Elten) Traiect. dioc., in 22 an. sue et. constit., in abbam. d. eccl. el. de disp. sup. def. et. ( committ. mag. Petro de Mera prep. eccl. Embricen. [Traiect. dioc.]) 17. apr. 1443 S 391 146v."@la .

ex:P_p11_had_participant_obligationsbeauftragter_participated_in_as_obligationsbeauftragter a owl:ObjectProperty ;
    rdfs:label "P11 had participant Obligationsbeauftragter (participated in as Obligationsbeauftragter)"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz von Activity mit einer Person, die stellvertretend für eine andere Person die Zahlungsverpflichtung für den Empfang einer Pfründe an der Kurie abgibt; eingeleitet durch oblig. p. m."@de ;
    skos:example "RG 5/40: o.s.a (obligatio super annata) per Johannem Scade procuratorem causarum in Romana curia"@la,
        "RG II 00012: Anselmus abb. mon. s. Petri Novellarien [o. s. Ben.] Argent. dioc. oblig. p. m. Johannis Kesseler dec. eccl. s. Jacobi Bamberg. et recogn. oblig. pro Johanne predec. 23 iul. 1388 O 48 106v."@la .

ex:P_p11_had_participant_petent_participated_in_as_petent a owl:ObjectProperty ;
    rdfs:label "P11 had participant Petent (participated in as Petent)"@de ;
    rdfs:domain ex:C_gnadenerweis ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz der Activity Gnadenerweis mit einer Person, die Empfänger des Gnadenerweises ist."@de .

ex:P_p11_had_participant_pfrundenanwarter_participated_in_as_pfrundenanwarter a owl:ObjectProperty ;
    rdfs:label "P11 had participant Pfründenanwärter (participated in as Pfründenanwärter)"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz von Activity mit einer Person, die als Pfründenanwärter auftritt."@de ;
    skos:example """Stephanus Bittinger ist in diesem Kontext ein Pfründenanwärter;  Johannes Wassemberg der Petent:

RG VIII 03783: Johannes Wassemberg (Wassenberg(h), Wasserberg) cler. Argent. qui vig. gr. expect. perp. vicar. par. eccl. in Tungsenheim Argent. dioc. (cuius fruct. satis modici val. ) vac. p. o. Henrici Grummel de Hagennowe acc. quarum coll. ad Georgium Zorn prep. eccl. s. Petri iunior. Argent. spectat quem Stephanus Bittinger cler. pretextu gr. expect. ad parendum proc. requisivit: de n. prom. ad 2 an. 6. apr. 1462 S 549 290rs."""@la .

ex:P_p11_had_participant_pfrundenverlierer_participated_in_as_pfrundenverlierer a owl:ObjectProperty ;
    rdfs:label "P11 had participant Pfründenverlierer (participated in as Pfründenverlierer)"@de ;
    rdfs:domain ex:C_pfrundenentzug_privatio ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz von Pfründenentzug mit der Person, der die Pfründe entzogen worden ist."@de .

ex:P_p11_had_participant_rechtsbeistand_participated_in_as_rechtsbeistand a owl:ObjectProperty ;
    rdfs:label "P11 had participant Rechtsbeistand (participated in as Rechtsbeistand)"@de ;
    rdfs:domain ex:C_gerichtsprozess ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_prozessbeteiligter_participated_in_as_prozessbeteiligter ;
    skos:definition "Verbindet eine Instanz der Activity Gerichtsprozess mit einer Person, die einen Kläger oder Beklagten in einem Gerichtsprozess unterstützt."@de .

ex:P_p11_had_participant_resignationsempfanger_participated_in_as_resignationsempfanger a owl:ObjectProperty ;
    rdfs:label "P11 had participant Resignationsempfänger (participated in as Resignationsempfänger)"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz von Activity mit einer Person, in deren Hände ein Amt resigniert wurde."@de .

ex:P_p11_had_participant_schuldner_participated_in_as_schuldner a owl:ObjectProperty ;
    rdfs:label "P11 had participant Schuldner (participated in as Schuldner)"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz von Activity mit einer Person, die als Schuldner auftritt."@de .

ex:P_p11_had_participant_weihempfanger_participated_in_as_weihempfanger a owl:ObjectProperty ;
    rdfs:label "P11 had participant Weihempfänger (participated in as Weihempfänger)"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz von Activity, mit einer Person, die eine Weihe empfangen hat."@de .

ex:P_p11_had_participant_zahlungsbeauftragter_participated_in_as_zahlungsbeauftragter a owl:ObjectProperty ;
    rdfs:label "P11 had participant Zahlungsbeauftragter (participated in as Zahlungsbeauftragter)"@de ;
    rdfs:domain ex:C_geldzahlung ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz der Activity Geldzahlung mit einer Person, die für eine andere Person die Ausführung der Geldzahlung übernommen hat."@de ;
    skos:example "RG III 00213: […] solv. p. m. Georgii Vredelant 20 fl. […]"@la .

ex:P_p11_had_participant_zahlungsempfanger_participated_in_as_zahlungsempfanger a owl:ObjectProperty ;
    rdfs:label "P11 had participant Zahlungsempfänger (participated in as Zahlungsempfänger)"@de ;
    rdfs:domain ex:C_geldzahlung ;
    rdfs:range ex:C_actor_e39 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz der Activity Geldzahlung mit einem Actor, der das Geld erhält."@de .

ex:P_p11_had_participant_zeuge_participated_in_as_zeuge a owl:ObjectProperty ;
    rdfs:label "P11 had participant Zeuge (participated in as Zeuge)"@de ;
    rdfs:domain ex:C_event_e5 ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz von Event mit einer Person, die als Zeuge agiert."@de ;
    skos:example "Adolphus filius ducis Cleven. testis 21. febr. 1440 DC 20 141r."@la,
        "Jacobus Nedermolen cler. Colon. dioc. testis super quadam oblig. 28 iul. 1409 M 8."@la,
        "Johannes de Bulgaro cler. Colon. dioc. testis super quadam solut. 8 oct. 1409 M 11v."@la .

ex:P_p141_in_the_role_of a owl:ObjectProperty ;
    rdfs:label "P14.1 in the role of"@de ;
    rdfs:domain ex:C_actor_e39 ;
    rdfs:range ex:C_rolle ;
    skos:definition "\"This property specifies the nature of an actor’s participation in an activity.\" (CIDOC)"@en .

ex:P_p14_carried_out_by_performed a owl:ObjectProperty ;
    rdfs:label "P14 carried out by (performed)"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range ex:C_actor_e39 ;
    skos:definition "\"This property describes the active participation of an instance of E39 Actor in an instance of E7 Activity.\" (CIDOC)"@en .

ex:P_p168_place_is_defined_by_defines_place a owl:ObjectProperty ;
    rdfs:label "P168 place is defined by (defines place)"@de ;
    rdfs:domain ex:C_place_e53_ort ;
    rdfs:range ex:C_space_primitive_e94 ;
    skos:definition "\"This property associates an instance of E53 Place with an instance of E94 Space Primitive that defines it. […]\" (CIDOC)"@en .

ex:P_p190_has_symbolic_content a owl:ObjectProperty ;
    rdfs:label "P190 has symbolic content"@de ;
    rdfs:domain ex:C_appellation_e41_name ;
    rdfs:range ex:C_string_e62 ;
    skos:definition "\"This property associates an instance of E90 Symbolic Object with a complete, identifying representation of its content in the form of an instance of E62 String. […]\" (CIDOC)"@en .

ex:P_p1_is_identified_by_identifies a owl:ObjectProperty ;
    rdfs:label "P1 is identified by (identifies)"@de ;
    rdfs:domain ex:C_thing ;
    rdfs:range ex:C_appellation_e41_name ;
    skos:definition "\"This property describes the naming or identification of any real-world item by a name or any other identifier.\" (CIDOC)"@en .

ex:P_p2_has_type_is_type_of a owl:ObjectProperty ;
    rdfs:label "P2 has type (is type of)"@de ;
    rdfs:domain ex:C_thing ;
    rdfs:range ex:C_typ_e55 ;
    skos:definition "\"This property allows sub typing of CIDOC CRM entities –a form of specialisation – through the use of a terminological hierarchy, or thesaurus.\" (CIDOC)"@en .

ex:P_p53_has_former_or_current_location a owl:ObjectProperty ;
    rdfs:label "P53 has former or current location"@de ;
    rdfs:domain ex:C_actor_e39 ;
    rdfs:range ex:C_place_e53_ort ;
    skos:definition "\"This property identifies an instance of E53 Place as the former or current location of an instance of E18 Physical Thing [Oberklasse von E39 Akteur].\""@en .

ex:P_p7_took_place_at_witnessed a owl:ObjectProperty ;
    rdfs:label "P7 took place at (witnessed)"@de ;
    rdfs:domain ex:C_event_e5 ;
    rdfs:range ex:C_place_e53_ort ;
    skos:definition "\"This property describes the spatial location of an instance of E4 Period [und deren Unterklasse E5 Event].\" (CIDOC)"@en .

ex:P_p89_falls_within_contains a owl:ObjectProperty ;
    rdfs:label "P89 falls within (contains)"@de ;
    rdfs:domain ex:C_place_e53_ort ;
    rdfs:range ex:C_place_e53_ort ;
    skos:definition "\"This property identifies an instance of E53 Place that falls wholly within the extent of another instance of E53 Place.\" (CIDOC)"@en ;
    skos:example "\"Stendal\" falls within \"Diözese Magdeburg\""@de .

ex:P_refers_to_bezieht_sich_auf a owl:ObjectProperty ;
    rdfs:label "refers_to"@de ;
    rdfs:domain ex:C_thing ;
    rdfs:range ex:C_thing ;
    skos:altLabel "bezieht_sich_auf"@de .

ex:P_wird_besetzt_durch a owl:ObjectProperty ;
    rdfs:label "wird_besetzt_durch"@de ;
    rdfs:domain ex:C_pfrunde ;
    rdfs:range ex:C_kollator .

ex:ontology a owl:Ontology .

ex:C_ablass_indulgenz a owl:Class ;
    rdfs:label "Ablass"@de ;
    skos:altLabel "Indulgenz"@de ;
    skos:definition """Nachlass von Sündenstrafen (Bearbeitungshinweise, S. 26).

"Ablassprivilegien werden in der Regel zugunsten von Kirchen verliehen. Zu den Ablasswerken, die der Erwerber erfüllen muss, können nicht nur geistliche Übungen, sondern auch konkrete Hilfe bei der baulichen Sanierung oder beim Neubau der betreffenden Kirche gehören. Sie bleiben in der Regel unberücksichtigt. Die Anzahl der zu erwerbenden Ablasszeit steht im Genitiv (7 annorum, 100 dierum) und wird im Regest angegeben. Weggelassen wird der Zusatz et totidem quadragenarum (vierzigtägiges Fasten). Ebenso wird der Hinweis auf die Festtage, an denen die Ablässe gelten sollen, unterdrückt (in den Suppliken oft generell: in duobus festis). Im Genehmigungsvermerk der Suppliken wird gelegentlich die Ablasszeit geändert, was festgehalten werden sollte (de indulg. 10 an., Conc. 7 an.). Die Ablassprivilegien werden in der Regel auf Dauer (perpetue) gewährt; im Genehmigungsvermerk kann jedoch die Geltungsdauer befrist werden. Dies wird jedoch im Regest in der Regel nicht mitgeteilt, da es sonst leicht zu Verwechslungen mit den Ablasszeiten kommt (conc. 7 an., conc. ad 7 an.). Gelegentlich werden auch vollkommene Ablässe (indulg. plen.) für einzelne Kirchen beantragt. Wird ein Ablassprivileg ad instar verliehen, so sollte die Kirche, nach der der Ablass sich richtet, im Regest genannt werden (z. B. S. Francesco in Assisi, S. Marco in Venedig).
Der Begriff indulgentia darf nicht mit dem Begriff indultum verwechselt werden, der im allgemeinen Sinn von gratia, licentia oder dispensatio gebraucht wird (Bearbeitungshinweise, S. 60)."""@de ;
    skos:example "RG 6/5255: […] par. eccl. s. Nicolai Halberstad. dioc. : supplic. Friderico marchione Brandenburg. de relax. Fiat de 5 an. 8. mart. 1449 S 434 97r."@la,
        "RG V 00073: RG V 00073 - Aybling Frising. dioc. par. eccl. b. Marie in A.: de indulg. 19. iul. 1435 S 316 87vs."@la,
        "RG VI 00126: Aldenburg eccl. s. Georgii mart. in op. Nuemburg. dioc. : supplic. Frederico duce Saxonie de relax. 7 an. 21. nov. 47 S 421 85vs, Fiat de 3 an. 3. mai. 1448 V 387 331rs."@la,
        "translatio indulgentiae: RG VI 05089: […] de transl. indulg. in die s. Theoderi mart. p. Eugenium IV. conc. ad festum pasce […]"@la .

ex:C_akademischer_grad a owl:Class ;
    rdfs:label "Akademischer_Grad"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Akademische Grade sind an Universitäten erworbene Abschlüsse, die anschließend offiziell als Titel angeführt werden dürfen."@de .

ex:C_beruf_occupation a owl:Class ;
    rdfs:label "Beruf"@de ;
    skos:altLabel "occupation"@en ;
    skos:definition "Dauerhafte, qualifizierte Tätigkeit zur Sicherung des Lebensunterhalts."@de .

ex:C_entsendung a owl:Class ;
    rdfs:label "Entsendung"@de ;
    rdfs:subClassOf ex:C_activity_e7 ;
    skos:definition "Eine Person wird von jemandem irgendwohin geschickt, um etwas zu tun."@de ;
    skos:example "Cillinus ep. Pergamen. missus ad partes Germanie ad ep. Forlivien.: recip. 26 fl. 3 baiocos 26.aug.75 FC I 846 199r"@la,
        "RG I 00122: Angelus o. Min. minister generalis a Carolo rege Francorum ad Alamannie partes destinatus A 232 34v 253 511."@la,
        "RG II 00014: Baldo de Lavello utr. iur. doct. causarum palat. ap. advocatus can. Cuman. nuntius ad Lombardiam et Alamanniam destin. m. capiendi etc. Roberto adherentes 15 iul. 1382 V 310 258v."@la .

ex:C_expeditionsmodalitat a owl:Class ;
    rdfs:label "Expeditionsmodalität"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Einige Regesten enthalten Angaben zu den Expeditionsmodalitäten des Gnadenbriefes. Diese Angaben finden sich sowohl in Fällen, in denen ein Brief schon ausgestellt wurde (RG IV 00509, motu proprio für eine Provision, Lateranregister), als auch in solchen, in denen uns nichts über den Ausstellungsstatus des Briefes bekannt ist (RG IV 00241, motu proprio, Supplikenregister)."@de .

ex:C_fondo_camerale_primo_archivio_di_stato_di_roma_fondo_camerale_primo a owl:Class ;
    rdfs:label "Fondo_Camerale_Primo"@de ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale Primo"@la .

ex:C_kirchlicher_stand a owl:Class ;
    rdfs:label "Kirchlicher_Stand"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Der kirchliche Stand bezeichnet die grundlegende Einteilung der Gläubigen innerhalb der Kirche nach ihrer Rolle und Lebensform, wobei zwischen Laien und Klerikern unterschieden wird."@de .

ex:C_kollator a owl:Class ;
    rdfs:label "Kollator"@de ;
    skos:definition "Ein Kollator ist diejenige Person oder Institution, die das Recht hat, eine Pfründe zu besetzen (Kollaturrecht, collatio)."@de ;
    skos:example "RG III 00004: […] gr. de 1 seu 2 benef. ad coll. ep. etc. Traiect. ac prep. et capit. eccl. s. Lebuini Dauentr.Traiect. dioc. […]"@la .

ex:C_nachbesserung a owl:Class ;
    rdfs:label "Nachbesserung"@de ;
    skos:definition "Nachbesserung bezeichnet einen päpstlichen Gnadenakt, durch den ein bereits gewährter oder beantragter Rechtszustand nachträglich ergänzt, berichtigt oder wirksam gemacht wird."@de .

ex:C_non_obstanz a owl:Class ;
    rdfs:label "Non-Obstanz"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Klauseln, die andere Regelungen / Tatsachen außer Kraft setzen"@de ;
    skos:example "RG IV 00014: Adam Foyllen (Folen) de Yrmetrode de conf. par. eccl. in Wiilre Trever. dioc. vac. p. o. Sifridi de Westerburg, n. o. can. et preb. Trever. c. cantor. 30 apr. 1425 S 183 85r."@la .

ex:C_papstliche_littera a owl:Class ;
    rdfs:label "Päpstliche_Littera"@de ;
    skos:definition "Das Schriftstück, das einem Petenten ausgehändigt wird, nachdem die Supplik bewilligt worden ist, vgl. Gnadenerweise (littera declaratoria, testimonialis, conservatoria etc.)."@de ;
    skos:example "RG II 01102: […] cass. litteras de translatione eccl. Verden. ad op. Lunenburg. et ad par. eccl. s. Johannis in op. Lunenburg. […]"@la,
        "RG II 05006: […] cass. litt. de restit. Johannis in vicar. par. eccl. s. Viti […]"@la .

ex:C_patrozinium a owl:Class ;
    rdfs:label "Patrozinium"@de ;
    skos:definition """"[…] Mit zunehmender Heiligenverehrung wuchs die Zahl der Kirchen, die einem bestimmten Hl. als P[atron] geweiht waren. Als Kirchen-P. wurde gewöhnlich nur der od. die Heiligen bestimmt, v. denen man die bedeutendsten Reliquien besaß. Die Dom-, Stifts- u. Pfarrkirchen hatten oft einen reichen Reliquienschatz. […] Außer den Mart. [!] waren manche Kirchen seit dem späten MA auch Bekennern, Glaubensgeheimnissen (Dreifaltigkeit), dem hl. Kreuz od. ähnlichen tituli geweiht (Titulus). Eine wichtige Rolle spielten persönl. Beziehungen der Kirchengründer zu hl. Stätten […] Zahlreiche Patrozinien strahlten v. den Gräbern der ersten Glaubensboten aus in die Diöz. u. auch darüber hinaus […] Im ma. Eigenkirchenwesen genossen bei der Wahl der Schutz-Hll. der v. den Grundherren gestifteten od. abhängigen Kirche die P.e der sozial führenden Stände den Vorrang […] Die Verehrung des Kirchen-P. wird in der Regel auch dann fortgesetzt, wenn der betr. Kult in der kirchl. Öffentlichkeit seine Bedeutung verliert. Das Patrozinium ist endgültig […]"

(Alois Schröer: Patron, Patronin, Patrozinium. In: Walter Kasper (Hrsg.): Lexikon für Theologie und Kirche. 3. Auflage. Band 7. Herder, Freiburg im Breisgau 1998, Sp. 1478-1480)."""@de ;
    skos:example "s. Catherine: RG VI 00051: Adrianus de Vinea cap. ad alt. s. Catherine in par. eccl. de Baerderwiic Leod. dioc. disp. recip. benef. eccles. n. o. def. nat. ( s. s.) ac d. capn. (4 m. arg. ) 9. ian. 1453 L 492 151vs."@la .

ex:C_pfrundenentzug_privatio a owl:Class ;
    rdfs:label "Pfründenentzug"@de ;
    rdfs:subClassOf ex:C_activity_e7 ;
    skos:altLabel "privatio"@la ;
    skos:definition "Angaben zum Entzug einer Pfründe."@de ;
    skos:example "RG V 00014: Adam de Mailverch cler. Leod. dioc., ex utr. de mil. gen., cui post priv. Johannis Pollart ob adhes. concil. Basil. post transl. p. dec. eccl. b. Marie Aquen. capel. s. Salvatoris prope et e.m. Aquen. d. dioc. (6 m. arg. ) coll. est de nova prov. 18. sept. 1440 S 367 195vs."@la .

ex:C_pfrundenpflicht a owl:Class ;
    rdfs:label "Pfründenpflicht"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Pflichten, die mit einer Pfründe verbunden sind."@de .

ex:C_pfrundenschatzwert a owl:Class ;
    rdfs:label "Pfründenschätzwert"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Der Pfründenschätzwert ist die geschätzte Höhe eines Jahreseinkommen der jeweiligen Pfründe."@de ;
    skos:example "de prepos. et can. et preb. eccl. Quinqueecclesien. (300 fl. ): Albertus de Hangach Albertus de Hangach (Hangnach, Hangas) de nob. gen., prothonot. cancellariae regis Hungarie de prepos. et can. et preb. eccl. Quinqueecclesien. (300 fl. ) vac. p.o. cuiusdam Gregorii; n.o. beneff. Agrien. [MHI II 859, p. 226] 30. iun. 45 S 406 177r, L 424 18r, de prorog. exped. litt. [MHI II 876, p. 230] 27. nov. 45 S 408 263v, solv. 60 fl. pro parte ann. p.m. mag. Thadei de Tervisio 29. ian. 46 IE 412 47r, IE 413 47r, Q 1122 25r, solv. 70 fl. pro compositione residui ann. p.m. Clementis de Gara (Gera) 27. sept. 1446 IE 412 78v, IE 413 78v, Q 1122 66v."@la .

ex:C_prabende a owl:Class ;
    rdfs:label "Präbende"@de ;
    skos:definition "Ist das Einkommen einer Stiftsstelle."@de .

ex:C_prozessausgang a owl:Class ;
    rdfs:label "Prozessausgang"@de ;
    skos:definition "Das Ergebnis eines Gerichtsprozesses."@de .

ex:C_space_primitive_e94 a owl:Class ;
    rdfs:label "Space Primitive (E94)"@de ;
    skos:definition "\"This class comprises instances of E59 Primitive Value for space that should be implemented with appropriate validation, precision and references to spatial coordinate systems to express geometries on or relative to Earth, or on any other stable constellations of matter, relevant to cultural and scientific documentation. […]\" (CIDOC)"@en ;
    skos:example "\"<gml:Point gml:id=\"p21\" srsName=\"http://www.opengis.net/def/crs/EPSG/0/4326\"><gml:coordinates>45.67, 88.56</gml:coordinates> </gml:Point> [Coordinate Information in GML]\" (CIDOC)"@en,
        "\"POLYGON ((30 10, 40 40, 20 40, 10 20, 30 10)) [Well-Known Text (WKT)]\" (CIDOC)"@en,
        "\"“40°31'17.9\"N 21°15'48.3\"E” [A single point for approximating the centre of the city of Kastoria, Greece]\" (CIDOC)"@en .

ex:C_temporare_aufgabe a owl:Class ;
    rdfs:label "Temporäre_Aufgabe"@de ;
    skos:definition "Aufgaben, die kein dauerhaftes Amt bezeichnen."@de .

ex:C_tod_e69 a owl:Class ;
    rdfs:label "Tod (E69)"@de ;
    rdfs:subClassOf ex:C_event_e5 ;
    skos:definition "Eine Person ist verstorben."@de ;
    skos:example """defunctus:
RG IV 00246: Albertus Stoghusen (Stockhuss) vic. in eccl. ss. Petri et Pauli op. Citzen. Nuemburg. dioc. in curia presens: de surrog. ad iura Georgii Hofeman cler. Merseburg. defuncti in curia et quond. Johannis Gerardi cler. qui litig. sup. capella s. Anne op. Citzen. Nuemburg. dioc. vac. p. o. Cunradi de Jhenis, n. o. par. eccl. seu vicar. in Lobda d. dioc. 14 mart. 1425 S 192 236v."""@la,
        """mori:
RG V 05473: Johannes Richardi cler. Paderburn. dioc. de surrog. ad iur. quond. Rudolphi Frederici de Saxonia <cler.> (quem tamquam Eugenio IV. adherentem Johannes Cometaw (Cometabo) <cler. Prag. dioc.> tunc cancellarius quond. Alexandri [de Masovia] ep. Trident. adversarius eius in lite sup. par. eccl. Vallis Flenmarum Trident. dioc. vac. p.o. Johannis de Fundo succollect. capi et incarcerari et in carceribus mori fecit) in d. par. eccl. Vallis Flenmarum Trident. dioc. (20 m. arg. ); <n.o. vicar. ad alt. ss. Petri et Pauli in eccl. ss. Johannis et Dionisii Hervorden. Paderburn. dioc.> 2. ian. 45 S 402 48rs, 15. mart. 1445 S 404 122r, ( fragm., cass. ) s.d. L 411 99v."""@la,
        """obire: 
RG VIII 02311: Jacobus Jacobi Noenkuns (Noenkyns) presb. Traiect. dioc., mag. in art. , dec. colleg. eccl. s. Pancratii in Voirn d. dioc., Franconis com. de Oestervan (Oestervunt) ipsius eccl. patron. consiliarius dec. eccl. s. Pancratii in Voirn Traiect. dioc.: de surrog. ad iur. etiam Petri Boostenzween qui obiit in possessione d. par. eccl. exist. (18 m. arg. ) 21. iun. 1459 S 518 306vs."""@la,
        """obitus:
RG IV 00003: Abraham cler. Cracov. de conf. par. eccl. in Sandzeiiouicze Gneznen. dioc. vac. p. o. Martini Landach sup. qua litig. contra Paulum de Schorowo cler. 13 sept. 1419 S 131 141v."""@la,
        """quondam: 
RG IV 00029: Alheydis relicta quond. Johannis Sibowen opidana op. Rostock Zwerin. dioc. rem. plen. 1 mart. 1425 L 256 295v."""@la .

ex:C_universitat a owl:Class ;
    rdfs:label "Universität"@de ;
    rdfs:subClassOf ex:C_institution ;
    skos:definition """Eine Bildungseinrichtung, an der verschiedene Fächer studiert und akademische Grade erworben werden können.

Vgl. Individuals für die einzelnen im RG vorkommenden Universitäten.

Achtung: Die Abkürzung univ. birgt Verwechslungsgefahr mit der Gesamtheit aller Bürger (eines Ortes) = universitas civium, civitatis, ville usw.
In einigen Fällen kann auch stud. (Studium) für Universität stehen, vgl. Abkürzungen RG."""@de .

ex:C_vakanzgrund a owl:Class ;
    rdfs:label "Vakanzgrund"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Der Grund, warum eine Pfründe frei geworden ist (vac.) oder frei werden wird (vacat.)."@de .

ex:C_weihegrad a owl:Class ;
    rdfs:label "Weihegrad"@de,
        "ordo"@la ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition """"Mit dem Ordo empfängt der Kleriker zunächst die innere Befähigung zur Ausübung von Weihegewalt überhaupt. Damit er sie aber wirklich ausüben darf, muß ihm das Recht hierzu vom Bischof übertragen werden. […]" (Sägmuller, Kirchenrecht I, 1914, S. 275); vgl. Kirchliches_Amt.

"Weihegrade: Während Gratian und Huguccio neun W.grade zählen, kennt →Ivo v. Chartres nur sieben, es fehlen der Psalmistat und der Episkopat. Die W.grade wurden eingeteilt in höhere W.grade, die unbedingt notwendig sind für die Feier der Liturgie (Priester und Diakone), und in niedere W.grade, die erst später mit dem Anwachsen der Kirche zur Unterstützung der ersten Gruppe hinzugefügt wurden (Ostiarier, Lektoren, Exorzisten [→Exorzismus] und Akolythen). Unter der Bezeichnung Priester (sacerdos) sind die Bf.e und Presbyter zusammengefaßt. Seit Gratian und Petrus Lombardus wird außerdem der Subdiakonat mit Rücksicht auf die damit verbundene Zölibatsverpflichtung von Theologen und Kanonisten des 12. und beginnenden 13. Jh. zu den ordines sacri gerechnet. Episkopat und Presbyterat wurden noch lange als gleich behandelt. Für die Hochscholastik und Spätscholastik bezeugt →Johannes Duns Scotus (99. J.), daß die Kanonisten den Episkopat allg. als bes. W.grad erklären. Die Theologen halten eher an der Siebenzahl der W.grade fest. Für Guillelmus Durantis (1. D.) ist der Episkopat das vollendete und vollkommene Priestertum. Für ihn ist die Jurisdiktionsgewalt, die zur Leitung des Volkes bestimmt ist, auf seiten des Bf.s zweifellos größer als auf seiten des Priesters. Von den meisten Theologen wird die Frage verneint, ob der Episkopat ein sakramentaler W.grad ist." (R. Puza, "Weihe, -grade, -hindernisse", in: LexMA 8, Sp. 2104-2106)."""@de .

ex:P_hat_gegenstand a owl:ObjectProperty ;
    rdfs:label "hat_Gegenstand"@de ;
    rdfs:domain ex:C_thing ;
    rdfs:range ex:C_thing ;
    skos:definition "Spezifiziert den thematischen oder inhaltlichen Fokus einer Klasseninstanz, ohne tiefergehende spezfische Festlegung der Beziehung."@de ;
    skos:example "Gnadenerweis vom Typ Absolution hat ein Gewaltdelikt zum Gegenstand."@de .

ex:P_p11_had_participant_prozessvorsteher_participated_in_as_prozessvorsteher a owl:ObjectProperty ;
    rdfs:label "P11 had participant Prozessvorsteher (participated in as Prozessvorsteher)"@de ;
    rdfs:domain ex:C_gerichtsprozess ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_prozessbeteiligter_participated_in_as_prozessbeteiligter ;
    skos:definition "Verbindet eine Instanz der Activity Gerichtsprozess mit einer Person, die in einem Gerichtsprozess als Richter auftritt."@de ;
    skos:example "RG IV 00007: […] sup. quib. litig. contra Johannem de Hamelburgh presb. coram Johanne Sindra officiali Patav. 29 apr. 1423 L 235 105v."@la,
        "RG V 01395: [...] iudex in lite sup. benef. Leod. dioc. […]"@la .

ex:C_appellation_e41_name a owl:Class ;
    rdfs:label "Appellation (E41)"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:altLabel "Name"@de ;
    skos:definition "Bezeichnungen für Orte, Institutionen und Personen."@de .

ex:C_geldzahlung a owl:Class ;
    rdfs:label "Geldzahlung"@de ;
    rdfs:subClassOf ex:C_activity_e7 ;
    skos:definition "Eine Geldzahlung ist die Übergabe von Geld von einer Partei an eine andere zur Erfüllung einer Verpflichtung, sei es aufgrund eines Vertrages, einer gesetzlichen Forderung oder einer freiwilligen Leistung."@de .

ex:C_kommissionsvermerk a owl:Class ;
    rdfs:label "Kommissionsvermerk"@de ;
    skos:definition """Der Verweis darauf, dass ein Fall zur weiteren Bearbeitung an eine andere Person oder Institution weitergeleitet wird.

Eine Commissio (lat. committere = „übertragen, anvertrauen“) ist die Übertragung der Zuständigkeit an eine Person oder Institution durch eine kirchliche Autorität, z. B. durch den Bischof, Erzbischof oder den Papst.

"Bei Commissionen werden schwierige Streitfälle, die durch die Gerichtsinstanzen bisher nicht zufriedenstellend geklärt werden konnten, in der Narratio mehr oder weniger ausführlich geschildert. Der Streitpunkt wird im Regest nur so weit referiert, dass verständlich wird, worum es geht. In der Dispositio beauftragt der Papst einen Auditor oder einen Bischof mit der Untersuchung des Falles und erteilt ihm dazu noch weitere Vollmachten (pot. citandi, pot. evocandi etc.), die im Regest unberücksichtigt bleiben. Die Dispositio wird i. d. R. sehr kurz zusammengefasst unter Angabe, wo (evtl. auch wie) der Fall entschieden werden soll" (Bearbeitungshinweise, S. 65)"""@de ;
    skos:example "RG V 00061: Agnes de Bronchorst (Brouchorst) de illustri gen., can. sec. eccl. [s. Viti] Altinen. (de Elten) Traiect. dioc., in 22 an. sue et. constit., in abbam. d. eccl. el. de disp. sup. def. et. ( committ. mag. Petro de Mera prep. eccl. Embricen. [Traiect. dioc.]) 17. apr. 1443 S 391 146v."@la .

ex:C_quellenbeleg a owl:Class ;
    rdfs:label "Quellenbeleg"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Quellenbelege für Events im RG beinhalten die Angabe der Fundstelle und ein dazugehöriges Datum, ggf. auch den Zusatz exped."@de ;
    skos:example "27. oct. 1445 S 408 31r"@la .

ex:C_rolle a owl:Class ;
    rdfs:label "Rolle"@de ;
    rdfs:subClassOf ex:C_typ_e55 ;
    skos:definition "Eine Rolle, die eine Person im Kontext eines Regests des RG einnehmen kann."@de .

ex:C_stiftsamt_leitung_dignitat a owl:Class ;
    rdfs:label "Stiftsamt_Leitung"@de ;
    skos:altLabel "Dignität"@de ;
    skos:definition """Stiftsämter, die Leitungsaufgaben beinhalteten. Propst an der Spitze, dann Dekan.

"Die vorliegenden Nachrichten gestatten es in Magdeburg nicht, einen eindeutigen Unterschied zwischen Dignitäten mit Jurisdiktions- und Ehrenvorrechten, Personaten, denen solche Rechte fehlten, und einfachen Ämtern zu machen. Die Quellen sprechen meist nur von Prelaturis super chorum nostrum spectantibus. Dazu rechnen sie unbedingt die Ämter des Propstes, des Dekans, des Scholasters und des Kantors (Cop. 91 BI. 103ff.). Gelegentlich aufgeführt werden Kustos und Kellner. Nicht zu den Prälaturen und Personaten gehören eindeutig die Ämter des Kämmerers, des Viztums und später die Würde des Seniors." (Wentz/Schwineköper, 1,1, S. 133)"""@de .

ex:C_typ_e55 a owl:Class ;
    rdfs:label "Typ (E55)"@de,
        "type"@en ;
    skos:definition """CIDOC CRM E55: "This class comprises concepts denoted by terms from thesauri and controlled vocabularies
used to characterize and classify instances of CIDOC CRM classes. Instances of E55 Type
represent concepts in contrast to instances of E41 Appellation which are used to name
instances of CIDOC CRM classes.
E55 Type is the CIDOC CRM’s interface to domain specific ontologies and thesauri. These can
be represented in the CIDOC CRM as subclasses of E55 Type, forming hierarchies of terms,
i.e., instances of E55 Type linked via P127 has broader term (has narrower term): E55 Type.
Such hierarchies may be extended with additional properties.\""""@en .

ex:P_has_duration a owl:DatatypeProperty ;
    rdfs:label "has_duration"@de ;
    rdfs:domain ex:C_activity_e7 ;
    rdfs:range xsd:duration ;
    skos:definition "Für quantifizierte Dauerangaben."@de ;
    skos:example "7 an.: RG 3/12: cum disp. retin. dign. cum decan. ad 7 an."@la .

ex:P_has_rg_id a owl:DatatypeProperty ;
    rdfs:label "has_RG_ID"@de ;
    rdfs:domain ex:C_event_e5 ;
    rdfs:range xsd:string .

ex:P_p11_had_participant_prozessbeteiligter_participated_in_as_prozessbeteiligter a owl:ObjectProperty ;
    rdfs:label "P11 had participant Prozessbeteiligter (participated in as Prozessbeteiligter)"@de ;
    rdfs:domain ex:C_gerichtsprozess ;
    rdfs:range ex:C_person_e21 ;
    rdfs:subPropertyOf ex:P_p11_had_participant_participated_in ;
    skos:definition "Verbindet eine Instanz der Activity Gerichtsprozess mit einer Person, die an einem Gerichtsprozess beteiligt ist."@de .

ex:C_amt a owl:Class ;
    rdfs:label "Amt"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Ein Amt ist eine offizielle Stellung oder Funktion, die eine Person innerhalb einer Organisation, eines Königreiches oder einer Kirche innehat. Es kann mit Einnahmen verbunden sein oder ehrenhalber ausgeübt werden."@de .

ex:C_fundstelle_quelle a owl:Class ;
    rdfs:label "Fundstelle"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:altLabel "Quelle"@de ;
    skos:definition "Fundstellen sind die Registerserien, aus denen sich die Inhalte der Regesten speisen und die in den RG-Bänden abgekürzt angegeben werden." .

ex:C_gnadenerweis a owl:Class ;
    rdfs:label "Gnadenerweis"@de ;
    rdfs:subClassOf ex:C_activity_e7 ;
    skos:definition "Einer Person durch den Papst gewährte Gnade; meist in Form eines Gnadenbriefes, der häufig nur noch als Abschrift in den vatikanischen Registerserien (vgl. Fundstellen) oder in der lokalen Überlieferung erhalten ist; manchmal aber auch im Original."@la .

ex:P_has_name a owl:ObjectProperty ;
    rdfs:label "has_name"@de ;
    rdfs:domain ex:C_person_e21 ;
    rdfs:range ex:C_string_e62 ;
    skos:example "Johannes Bodecker de Castronovo (RG VI 01496)"@la .

ex:C_institution a owl:Class ;
    rdfs:label "Institution"@de ;
    rdfs:subClassOf ex:C_actor_e39 ;
    skos:definition "Eine Institution ist für uns eine dauerhaft bestehende und rechtlich gefasste organisatorische Einheit mit kirchlichem oder weltlichem Charakter. Sie fungiert als strukturierender Rahmen für soziale, religiöse oder politische Aufgaben. Institutionen können im RG-Kontext grundsätzlich als Akteure auftreten; faktisch betrifft dies jedoch vor allem Kirchen, Stifte und Klöster. Institutionen sind georeferenzierbar, da sie nicht lediglich abstrakte Konzepte darstellen, sondern an konkrete Orte (Stadt, Pfarrkirche) gebunden sind oder eine größere räumliche Ausdehnung haben (Diözese, Grafschaft) gebunden sind. In der Regel ist eine Person über ein Amt einer Institution zugeordnet, wodurch eine räumliche Verortung möglich wird. Im RG können jedoch einzelne Glieder dieser Beziehungskette (insbesondere Amt oder Institution) fehlen."@de .

ex:C_orden a owl:Class ;
    rdfs:label "Orden"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "Kirchliche Gemeinschaft; Gelübde zu Gehorsam, Armut und Keuschheit; abzugrenzen von Stiften und anderen kirchlichen Gemeinschaften (Kalandsbrüderschaft), die kein Ordensgelübde ablegen / Privatbesitz haben dürfen."@de .

ex:C_pfrunde a owl:Class ;
    rdfs:label "Pfründe"@de ;
    skos:definition "Eine Pfründe ist ein adressierbares kirchliches Amt, das in der Regel mit einer Einkunft versehen ist."@de .

ex:C_place_e53_ort a owl:Class ;
    rdfs:label "Place (E53)"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:altLabel "Ort"@de ;
    skos:definition "\"This class comprises extents in the natural space we live in, in particular on the surface of the Earth, in the pure sense of physics: independent from temporal phenomena and matter. They may serve describing the physical location of things or phenomena or other areas of interest. Geometrically, instances of E53 Place constitute single contiguous areas or a finite aggregation of disjoint areas in space which are each individually contiguous. They may have fuzzy boundaries.\" (CIDOC)"@en ;
    skos:example "Berlin"@de,
        "Diözese Magdeburg"@de,
        "Grafschaft Ruppin"@de .

ex:C_string_e62 a owl:Class ;
    rdfs:label "String (E62)"@de ;
    skos:definition "\"This class comprises coherent sequences of binary-encoded symbols. They correspond to the content of an instance of E90 Symbolic object. Instances of E62 String represent only the symbol sequence itself.\" (CIDOC)"@en .

ex:C_gerichtsprozess a owl:Class ;
    rdfs:label "Gerichtsprozess"@de ;
    rdfs:subClassOf ex:C_activity_e7 ;
    skos:definition "Ein Gerichtsprozess ist ein rechtlich geregeltes Verfahren vor einem zuständigen Gericht, in dem ein Rechtsstreit zwischen zwei oder mehr Parteien geprüft und durch ein Urteil oder einen Beschluss entschieden wird."@de ;
    skos:example "RG II 06298: […] cass. processus ab Urbano VI contra eum fact. […]"@la,
        "RG III 00015: Bertoldus Denen (Deynen) de Wildunghen lic. in decr., in iure can. lic. prov. super can. et preb. maiore ac prepos. eccl. Lubic. vac. per ob. Nicolai de Insula, collect. in dioc. Lubic., n. o. proc. de can. et preb. eccl. Herbip. ( dim. ) ac archidiac. in Ippenhouen in eccl. Herbip. ( dim. ) 7 iul. 1409 L 138 187 (cassata!)."@la,
        "RG IV 10880: […] m. aggravandi processus contra nob. Sibrandum Lubrandi domicellum d. dioc. qui (ut quond. Edo Wemkens laicus) ipsum M. spoliari fecit […]"@la,
        "RG V 00081: Albanus Seyfricstorffer de surrog. ad iur. Jacobi Smid ( resig. ) in par. eccl. in Otting Salzeburg. dioc. (12 m. arg., quam ipse A. possidet) sup. qua vac. p.o. Johannis Smalczl litig. contra Martinum Lienprechil 26. oct. 1437 S 341 174vs."@la,
        "RG VI 02822: […] de commiss. ad abol. litis inter eum et exemptos in civit. et dioc. Eistet. […]"@la,
        "RG VIII 00135: […] de advoc. et commiss. cause […]"@la .

ex:C_actor_e39 a owl:Class ;
    rdfs:label "Actor (E39)"@de ;
    rdfs:subClassOf ex:C_thing ;
    skos:definition "E39 Actor: \"This class comprises people, either individually or in groups, who have the potential to perform intentional actions of kinds for which someone may be held responsible.\""@en .

ex:C_event_e5 a owl:Class ;
    rdfs:label "Event (E5)"@de ;
    skos:definition "E5 Event: \"This class comprises distinct, delimited and coherent processes and interactions of a material nature, in cultural, social or physical systems, involving and affecting instances of E77 Persistent Item [beinhalten E39 Actor mit den Unterklassen E74 Group und E21 Person] in a way characteristic of the kind of process. Typical examples are meetings, births, deaths, actions of decision taking, making or inventing things, but also more complex and extended ones such as conferences, elections, building of a castle, or battles.\""@de .

ex:P_p11_had_participant_participated_in a owl:ObjectProperty ;
    rdfs:label "P11 had participant (participated in)"@de ;
    rdfs:domain ex:C_event_e5 ;
    rdfs:range ex:C_actor_e39 ;
    skos:definition "\"This property describes the active or passive participation of instances of E39 Actors in an instance of E5 Event. […]\" (CIDOC)"@en .

ex:C_activity_e7 a owl:Class ;
    rdfs:label "Activity (E7)"@de ;
    rdfs:subClassOf ex:C_event_e5 ;
    skos:definition "E7 Activity: \"This class comprises actions intentionally carried out by instances of E39 Actor that result in changes of state in the cultural, social, or physical systems documented. This notion includes complex, composite and long-lasting actions such as the building of a settlement or a war, as well as simple, short-lived actions such as the opening of a door.\""@en .

ex:C_thing a owl:Class .

ex:C_person_e21 a owl:Class ;
    rdfs:label "Person (E21)"@de ;
    rdfs:subClassOf ex:C_actor_e39 ;
    skos:definition "\"This class comprises real persons who live or are assumed to have lived.\""@de ;
    skos:example "\"explizit\": RG V 09440: Wilhelm Waghet"@la,
        "\"implizit\" uxor: RG IV 00045: Adulphus de Lohusen domic. Colon. et uxor alt. port. 6 ian. 1423 L 237 60r."@la .
```

## Frühere Modellierungsbeispiele (Kontext)
Nutze diese Beispiele zur Orientierung für Benennung, Granularität und Modellierungsmuster.

--- Beispiel 1 ---
**Regest/Prompt:**
```
N/A
```

**Erläuterung:**
### 1) Modellierungsziel (entscheidungsorientiert)
- Ziel ist eine knappe, aber semantisch reichhaltige Modellierung des Regests 10100004, die Personen, ihre kirchlichen Ämter, Zugehörigkeiten zu Kloster/Orden und die quellenmäßige Referenz abbildet.  
- Granularität: je eine Rolle-Instanz (Ereignis/Amtsausübung) pro namentlich genanntem Amtsträger (Adam = Abt) und pro namentlich genanntem Kleriker/Bezugsperson (Pilgrimus), statt nur Stichworte.  
- Stabiler Muster-Nutz: CIDOC-CRM-konforme Oberklassen (Person = E21, Rolle/Amtsausübung = E5_Event, Institution/Orden = E74_Group / E39_Actor, Dokument = E31_Document / Objekt) sowie Subproperties analog zu Beispiel (rg:holdsRole, rg:assignedToInstitution, rg:mentionedInSource).  
- Annotationen (Abb., mon., evtl. Ben.) werden als stringInRG erhalten und zugleich durch Typisierung (Abt = spezielle ClericRole; mon. = Monastery) semantisiert.  
- Unsichere Abkürzungen (z. B. "o. s.") werden konservativ als literal mit editorialNote erfasst und nur dort typisiert, wo die Evidenz klar ist (z. B. Ben. → Benedictiner (wahrscheinlich)).  
- Ergebnis: reproduzierbare TBox-Termliste und deterministische ABox-IRIs zur Integration in das Repertorium-Graph-Modell.

### 2) Extraktion (Evidenzliste)
- Personen
  - Adam — Evidenz: Header "Adam abb. mon. s. Lamperti" (Name: Adam).
  - Pilgrimus — Evidenz: Subentry "Pilgrimus." (Name: Pilgrimus).
- Institutionen / Orte
  - Kloster S. Lamperti (Monastery of St. Lampertus) — Evidenz: Header "mon. s. Lamperti".
  - Diocese Salzburg (Salzeburg. dioc.) — Evidenz: Subentry "Salzeburg. dioc."
- Rollen / Ämter / Zugehörigkeiten
  - Abt (Abb.) — Evidenz: Header "abb." (Annotation: Label Abt).
  - (wahrscheinlich) Benediktiner / Angehöriger eines Ordens — Evidenz: Subentry "Ben." (Abkürzung).
- Dokument / Signatur / Quelle
  - Archiv-/Foliobeleg "A 25317v." — Evidenz: Subentry "A 25317v."
- Ereignisse / Akte (rekonstruiert, konservativ)
  - Amtsausübung / Amtsinhaberschaft: Adam als Abt des Klosters St. Lamperti (Rollenereignis).
  - Personen-Angabe / Quellenbeleg: Pilgrimus als (wohl) Benediktiner, zugeordnet zur Diözese Salzburg, erwähnt in Quelle "A 25317v.".
- Datumsangaben
  - Keine expliziten Datumsangaben im Regest.

### 3) Coverage-Checkliste (Annotationen)
- Annotation: Label = Abt | Text = "abb."
  - Repräsentation: explizite Typisierung als rg:AbbotRole (Instanz des Klassenmodells rg:ClericRole / crm:E5_Event). Zusätzlich :stringInRG = "abb." auf der AbbotRole-Instanz; skos:editorialNote bei Unsicherheit nicht nötig (Annotation ist klar).
- Annotation: Label = Kloster | Text = "mon."
  - Repräsentation: Kloster als Instanz der Klasse rg:Monastery (SubClassOf crm:E39_Actor / E74_Group). Die Monastery-Instanz erhält :stringInRG = "mon." und rdfs:label "S. Lamperti" als identifizierender String.

(Es gab keine Subentry-Annotationen — alle vorhandenen Header-Annotationen sind oben abgedeckt.)

### 4) Modellplan

TBox-Termliste (Klassen & Properties, die im TTL verwendet werden)
- Klassen
  - rg:Person
    - SubClassOf: crm:E21_Person
    - Zweck: Individuen (Adam, Pilgrimus).
  - rg:ClericRole
    - SubClassOf: crm:E5_Event
    - Zweck: Ereignis/Amtsausübung (generische kirchliche Rolle).
  - rg:AbbotRole
    - SubClassOf: rg:ClericRole
    - Zweck: spezifische Rolle "Abt".
  - rg:Monastery
    - SubClassOf: crm:E39_Actor (oder crm:E74_Group)
    - Zweck: klösterliche Institution, z. B. S. Lamperti.
  - rg:Diocese
    - SubClassOf: crm:E4_Period
    - Zweck: kirchliche Sprengel (Salzburg).
  - rg:ReligiousOrder
    - SubClassOf: crm:E74_Group
    - Zweck: Ordenstyp (z. B. Benediktiner).
  - rg:Document (Quellverweis / Foliobeleg)
    - SubClassOf: crm:E31_Document
    - Zweck: Archiv-/Foliensignatur (A 25317v.).
- ObjectProperties
  - rg:holdsRole
    - SubPropertyOf: crm:P11_had_participant
    - Domain: rg:Person
    - Range: rg:ClericRole
    - Zweck: verbindet Person mit ihrer Amtsausübung.
  - rg:assignedToInstitution
    - SubPropertyOf: crm:P7_took_place_at
    - Domain: rg:ClericRole
    - Range: rg:Monastery (oder rg:Diocese)
    - Zweck: weist Amtsausübung einer Institution/Ort zu.
  - rg:hasOrderAffiliation
    - SubPropertyOf: crm:P2_has_type
    - Domain: rg:Person
    - Range: rg:ReligiousOrder
    - Zweck: Ordenszugehörigkeit (z. B. Benediktiner).
  - rg:mentionedInSource
    - SubPropertyOf: crm:P70_documents (oder crm:P65_shows_visual_item — konservativ crm:P70)
    - Domain: crm:E1_CRM_Entity (oder rg:Person / rg:ClericRole)
    - Range: rg:Document
    - Zweck: verbindet Personen/Instanzen mit der Quellreferenz.
- DataProperties
  - rg:stringInRG
    - SubPropertyOf: crm:P1_is_identified_by
    - Domain: rdfs:Resource
    - Range: xsd:string
    - Zweck: originaler String/Abr. wie "abb.", "mon.", "Ben.", "A 25317v.".
  - rg:hasName
    - SubPropertyOf: crm:P102_has_title? / crm:P1_is_identified_by
    - Domain: rg:Person
    - Range: xsd:string
    - Zweck: Transkribierter Name (z. B. "Adam", "Pilgrimus").

ABox-Plan (Individuen + wichtigste Beziehungen)
- Individuen (IRIs nach Schema)
  - :i_10100004_person_adam
    - rdf:type rg:Person
    - rg:hasName "Adam"^^xsd:string
    - rg:holdsRole :i_10100004_role_abt_adam
    - rg:mentionedInSource :i_10100004_doc_A_25317v (wenn Quelle belegt)
  - :i_10100004_role_abt_adam
    - rdf:type rg:AbbotRole
    - rg:stringInRG "abb."^^xsd:string
    - rg:assignedToInstitution :i_10100004_monastery_s_lamperti
  - :i_10100004_monastery_s_lamperti
    - rdf:type rg:Monastery
    - rdfs:label "S. Lamperti"@la (oder @de je nach Redaktion)
    - rg:stringInRG "mon. s. Lamperti"^^xsd:string
  - :i_10100004_person_pilgrimus
    - rdf:type rg:Person
    - rg:hasName "Pilgrimus"^^xsd:string
    - rg:hasOrderAffiliation :i_10100004_order_benedictine (wenn Ben. als Orden interpretiert)
    - rg:mentionedInSource :i_10100004_doc_A_25317v
    - ggf. rg:assignedToDiocese :i_10100004_diocese_salzburg (wenn Diözese klar zugeordnet)
  - :i_10100004_order_benedictine
    - rdf:type rg:ReligiousOrder
    - rdfs:label "Benedictiner"@de
    - rg:stringInRG "Ben."^^xsd:string
  - :i_10100004_diocese_salzburg
    - rdf:type rg:Diocese
    - rdfs:label "Salzburg"@de
    - rg:stringInRG "Salzeburg. dioc."^^xsd:string
  - :i_10100004_doc_A_25317v
    - rdf:type rg:Document
    - rdfs:label "A 25317v."@und
    - rg:stringInRG "A 25317v."^^xsd:string
    - skos:editorialNote "Quellbeleg wie im Regest angegeben"
- Wichtige Beziehungen (Kurzform)
  - :i_10100004_person_adam rg:holdsRole :i_10100004_role_abt_adam .
  - :i_10100004_role_abt_adam rg:assignedToInstitution :i_10100004_monastery_s_lamperti .
  - :i_10100004_monastery_s_lamperti rg:mentionedInSource :i_10100004_doc_A_25317v . (optional, wenn Quelle das belegt)
  - :i_10100004_person_pilgrimus rg:hasOrderAffiliation :i_10100004_order_benedictine .
  - :i_10100004_person_pilgrimus rg:mentionedInSource :i_10100004_doc_A_25317v .
  - :i_10100004_person_pilgrimus rg:assignedToDiocese :i_10100004_diocese_salzburg . (nur wenn Interpretation gesichert; sonst nur als literal / editorialNote)

### 5) TBox-Ergänzungen (lemma-spezifisch, nur wenn nötig)
(Neue Terme, die unmittelbar für dieses Lemma genutzt werden)
- Term-IRI: rg:AbbotRole
  - rdfs:label (@de): "Abt" / (@la evtl. "Abbas")
  - skos:definition: "Spezifische Amtsausübung als Abt; modelliert als Instanz einer kirchlichen Rolle/Amtsereignisses."
  - Begründung: notwendig, um die Annotation "abb." nicht nur als String, sondern als semantisch typisierte Amtsinstanz zu modellieren.
  - :stringInRG: "abb."
- Term-IRI: rg:Monastery
  - rdfs:label (@de): "Kloster"
  - skos:definition: "Kirchliche Institution/Torsionsform eines Ordensortes (z. B. S. Lamperti)."
  - Begründung: benötigt, um 'mon.' + Namen (S. Lamperti) als Institution zu typisieren; ermöglicht Beziehungen zu Rollen (Abt).
  - :stringInRG-Beispiel: "mon."
- Term-IRI: rg:ReligiousOrder
  - rdfs:label (@de): "Religionsorden" / "Orden"
  - skos:definition: "Institutioneller Typ / Gruppe kirchlicher Lebensformen (z. B. Benediktiner)."
  - Begründung: um 'Ben.' als Ordenszugehörigkeit typisiert zu erfassen.
  - :stringInRG-Beispiel: "Ben."

(Alle drei sind lemma-spezifisch und in der ABox genutzt.)

### 6) Fundamentale TBox-Defizite (abstrakt, optional)
(Kein zwingender Defizit, aber ein gelegentliches strukturelles Defizit im aktuellen kleinen Muster:)
- Vorschlag: rg:RoleType (oder rg:EcclesiasticalOfficeType) als Oberkonzept für Rolle-Typen
  - Term-IRI: rg:RoleType
  - rdfs:label (@de): "Rollen-Typ"
  - skos:definition: "Typisierung von Rollen/Ereignissen (z. B. Abt, Bischof) zur systematischen Katalogisierung."
  - Einordnung: rdfs:subClassOf rdf:Class (oder rdfs:subPropertyOf crm:P2_has_type wenn als Property implementiert)
  - Begründung: wiederkehrendes Problem: viele Regesten nennen Abkürzungen für Amtsbezeichnungen; ein standardisiertes Typenkonstrukt ermöglicht konsistente Taxonomien (Abt, Prior, Propst) und erleichtert Recherchen. -> Vorschlag, falls Ontologie noch keine konsistente Typenhierarchie für Ämter hat.
  - (Fundamental nur falls im gesamten Projekt noch nicht vorhanden.)

### 7) Unklarheiten / Risiken (max. 5 Punkte)
1. Unklarheit: Bedeutung von "o. s." im Subentry (nicht annotiert).  
   - Workaround: die Zeichenkette als Literal sichern (rg:stringInRG = "o. s.") und in skos:editorialNote vermerken "Bedeutung unklar — nicht interpretiert". Keine Typisierung, solange kein Editor-Klärung vorliegt.
2. Unklarheit: "Ben." Interpretation (Benediktiner vs. Benefizium vs. Beneficiar).  
   - Workaround: primäre Interpretation als "Benedictiner" (ReligiousOrder) mit skos:editorialNote "Interpretiert als 'Benediktiner' aufgrund häufiger Abkürzung; bei gegenteiliger Redaktion anpassen". Falls Redaktion verlangt, kann statt Order eine Rolle/Statusklasse verwendet werden.
3. Risiko: Zu starke Rekonstruktion der Aktart (z. B. Provision, Ernennung) ohne weitere Kontextdaten.  
   - Workaround: nur die Amtsinhaberschaft (role instance) und Quellenverweise modellieren; keine zusätzlichen Rechtsakte (Provision/Ernennung) annehmen.
4. Risiko: Diözese-Zuordnung (Salzeburg. dioc.) könnte sich auf Pilgrimus, auf eine Pfründe oder auf die Quelle beziehen.  
   - Workaround: Modelliere Diözese als Instanz und verknüpfe sie mit Pilgrimus via rg:assignedToDiocese nur wenn editorial plausibel; ansonsten nur als literal in :stringInRG am Person- oder Document-Objekt.
5. Konventionelles Risiko: Sprach-/Labelwahl (z. B. S. Lamperti in lat. oder dt. Form).  
   - Workaround: rdfs:label in der Form verwendet, wie Redaktion es bevorzugt; zusätzlich :stringInRG original belassen.

--- Ende Modellierungsplan ---

**TBox (Turtle):**
```ttl
rg:Person a owl:Class ;
  rdfs:label "Person"@de ;
  skos:definition "Individuum, das in einem Regest genannt wird (z. B. Adam, Pilgrimus)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E21_Person> ;
  skos:example "Adam" .

rg:ClericRole a owl:Class ;
  rdfs:label "Klerikale Rolle / Amtsausübung"@de ;
  skos:definition "Ereignis/Amtsausübung kirchlicher Natur (generische Klasse für geistliche Ämter)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E5_Event> ;
  skos:example "Abt" .

rg:AbbotRole a owl:Class ;
  rdfs:label "Abt"@de ;
  skos:definition "Spezifische Amtsausübung als Abt; modelliert als Instanz einer kirchlichen Rolle/Amtsereignisses."@de ;
  rdfs:subClassOf rg:ClericRole ;
  :stringInRG "abb." .

rg:Monastery a owl:Class ;
  rdfs:label "Kloster"@de ;
  skos:definition "Klösterliche Institution bzw. Niederlassung eines Ordens (z. B. S. Lamperti)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E39_Actor> ;
  skos:example "S. Lamperti" ;
  :stringInRG "mon." .

rg:Diocese a owl:Class ;
  rdfs:label "Diözese"@de ;
  skos:definition "Kirchlicher Sprengel / Diözese (z. B. Salzburg)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E4_Period> ;
  skos:example "Salzeburg. dioc." ;
  :stringInRG "Salzeburg. dioc." .

rg:ReligiousOrder a owl:Class ;
  rdfs:label "Religionsorden"@de ;
  skos:definition "Institutioneller Typ kirchlicher Lebensform (z. B. Benediktiner)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E74_Group> ;
  :stringInRG "Ben." .

rg:Document a owl:Class ;
  rdfs:label "Dokument / Quellbeleg"@de ;
  skos:definition "Archiv- oder Foliensignatur als Quellreferenz."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E31_Document> ;
  skos:example "A 25317v." ;
  :stringInRG "A 25317v." .

rg:holdsRole a owl:ObjectProperty ;
  rdfs:label "hat Rolle"@de ;
  skos:definition "Verknüpft eine Person mit einer Instanz ihrer Amtsausübung (Role/Event)."@de ;
  rdfs:domain rg:Person ;
  rdfs:range rg:ClericRole ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P11_had_participant> .

rg:assignedToInstitution a owl:ObjectProperty ;
  rdfs:label "zugeordnet zu Institution / Ort"@de ;
  skos:definition "Weist eine Amtsausübung einer Institution oder einem Ort zu."@de ;
  rdfs:domain rg:ClericRole ;
  rdfs:range rg:Monastery ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P7_took_place_at> .

rg:hasOrderAffiliation a owl:ObjectProperty ;
  rdfs:label "Ordenstyp-Zugehörigkeit"@de ;
  skos:definition "Ordenszugehörigkeit einer Person (z. B. Benediktiner)."@de ;
  rdfs:domain rg:Person ;
  rdfs:range rg:ReligiousOrder ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P2_has_type> .

rg:mentionedInSource a owl:ObjectProperty ;
  rdfs:label "erwähnt in Quelle"@de ;
  skos:definition "Verknüpft eine Entität mit der im Regest genannten Quelle / dem Dokument."@de ;
  rdfs:domain rdfs:Resource ;
  rdfs:range rg:Document ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P70_documents> .

rg:stringInRG a owl:DatatypeProperty ;
  rdfs:label "stringInRG"@de ;
  skos:definition "Direkter Oberflächenstring aus dem Regest (z. B. Abkürzungen)."@de ;
  rdfs:domain rdfs:Resource ;
  rdfs:range xsd:string ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by> .

rg:hasName a owl:DatatypeProperty ;
  rdfs:label "Name"@de ;
  skos:definition "Transkribierter Name einer Person, wie im Regest angegeben."@de ;
  rdfs:domain rg:Person ;
  rdfs:range xsd:string ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by> .
```

**ABox (Turtle):**
```ttl
:i_10100004_person_adam a rg:Person ;
  rg:hasName "Adam"^^xsd:string ;
  rg:holdsRole :i_10100004_role_abt_adam ;
  rg:mentionedInSource :i_10100004_doc_A_25317v .

:i_10100004_role_abt_adam a rg:AbbotRole ;
  rg:stringInRG "abb."^^xsd:string ;
  rg:assignedToInstitution :i_10100004_monastery_s_lamperti .

:i_10100004_monastery_s_lamperti a rg:Monastery ;
  rdfs:label "S. Lamperti"@la ;
  rg:stringInRG "mon. s. Lamperti"^^xsd:string ;
  rg:mentionedInSource :i_10100004_doc_A_25317v .

:i_10100004_person_pilgrimus a rg:Person ;
  rg:hasName "Pilgrimus"^^xsd:string ;
  rg:mentionedInSource :i_10100004_doc_A_25317v ;
  rg:hasOrderAffiliation :i_10100004_order_benedictine ;
  rg:assignedToInstitution :i_10100004_diocese_salzburg .

:i_10100004_order_benedictine a rg:ReligiousOrder ;
  rdfs:label "Benediktiner"@de ;
  rg:stringInRG "Ben."^^xsd:string .

:i_10100004_diocese_salzburg a rg:Diocese ;
  rdfs:label "Salzburg"@de ;
  rg:stringInRG "Salzeburg. dioc."^^xsd:string .

:i_10100004_doc_A_25317v a rg:Document ;
  rdfs:label "A 25317v."@und ;
  rg:stringInRG "A 25317v."^^xsd:string ;
  skos:editorialNote "Quellbeleg wie im Regest angegeben"@en .
```

--- Ende Beispiel 1 ---

--- Beispiel 2 ---
**Regest/Prompt:**
```
N/A
```

**Erläuterung:**
### 1) Modellierungsziel (entscheidungsorientiert)
- Ziel: Semantisch reichhaltige, CIDOC‑CRM‑kompatible Modellierung des Regests 10100005, die Person (Adam), seine soziale/provenienzielle Herkunft, seinen klerikalen Status sowie sein Verhältnis zu einem Benefiz/kollegialen Kapitel und zur Diözese Trier abbildet.  
- Granularität: für jede klar ersichtliche Rolle/Amtsbeziehung eine eigene Rollen‑(Ereignis‑)Instanz (mind.: clerical status, Benefice‑Holding); für jede Institution/Ort und jede Quellsignatur eigene Instanzen.  
- Muster: Oberklassen nach Projekt‑Konvention (rg:Person ← crm:E21; rg:ClericRole ← crm:E5; Institutionen ← crm:E39/E74; rg:Document ← crm:E31). Originalstrings/Abkürzungen werden vollständig als :stringInRG gespeichert; unsichere Auslegungen nur als editorialNotes.  
- Prinzipien: Historikerinnen‑Vorgaben (Konservativität) haben Priorität — keine spekulative Rekonstruktion von Aktarten; statt dessen modellierte Rolleninstanzen (z. B. BeneficeRole) und klare literale Sicherung aller Abkürzungen. Deterministische IRIs für ABox‑Individuen.  

### 2) Extraktion (Evidenzliste)
- Personen
  - Adam Corarii — Evidenz: Header "Adam Corarii de Marvilla cler. Trever. dioc."
- Orte / Provenienz
  - Marvilla (Ortsangabe in Namensteil "de Marvilla") — Evidenz: Header "de Marvilla"
  - Longuion (Ort der Kirche; evtl. Longuion/Longuion) — Evidenz: Subentry "s. Agathe de Longuion"
- Institutionen
  - Collegiate church / chapter of S. Agathe (kollegiale Kirche/Stift St. Agathe von Longuion) — Evidenz: Subentry "eccl. colleg. s. Agathe de Longuion"
  - Diocese Trier (Trever. dioc.) — Evidenz: Header‑Annotation Diözese: "dioc." und Subentry "Trever. dioc."
- Dokument / Quelle
  - Signatur "S 58 51 T" — Evidenz: Subentry-Ende "S 58 51 T."
- Rollen / Status / Ereignisse (konservativ, aus dem Text abgeleitet)
  - cler. (klerikaler Status) — Evidenz: Header "cler."
  - de benef. / Benefiz‑Bezug (Halted eines Benefiziums / Benefiz‑Zuweisung an das Kollegskapitel) — Evidenz: Subentry "de benef. ad coll. cap."
- Datumsangaben
  - Keine expliziten Datumsangaben im Regest.

### 3) Coverage-Checkliste (Annotationen)
- Annotation: Diözese | Text: "dioc."
  - Repräsentation: Instanz rg:Diocese (:i_10100005_diocese_trever) mit :stringInRG "Trever. dioc." und ggf. zusätzliches Alias/Label "Trever(en) / Trier"; verknüpft mit relevanten Entitäten (Person, Kirche) via rg:assignedToDiocese bzw. rg:hasEcclesiasticalJurisdiction (konservativ: rg:relatedToDiocese).
- (Keine Subentry-Annotationen vorhanden — alle übrigen Oberflächenstrings werden als :stringInRG gesichert und, wo Evidenz klar, semantisch typisiert.)

Konkrete Abkürzungen im Text werden wie folgt abgedeckt:
- "cler." → rg:ClericRole‑Instanz mit rg:stringInRG "cler." und Verknüpfung zur Person.
- "de benef." / "ad coll. cap." → rg:BeneficeRole (lemma‑spezifisch) mit rg:stringInRG "de benef. ad coll. cap." und rg:assignedToInstitution → Instanz der rg:CollegiateChurch mit rg:stringInRG "eccl. colleg. s. Agathe de Longuion".
- "S 58 51 T" → rg:Document‑Instanz mit :stringInRG exakt wie im Regest.

Alle originalen Oberflächenformen werden zusätzlich als Literale gehalten, redaktionelle Unsicherheiten als skos:editorialNote.

### 4) Modellplan

TBox-Termliste (Klassen & Properties, projektkonform)
- Klassen
  - rg:Person (rdfs:subClassOf crm:E21_Person)
  - rg:ClericRole (rdfs:subClassOf crm:E5_Event) — generische klerikale Rolle / Status
  - rg:BeneficeRole (rdfs:subClassOf rg:ClericRole) — Lemma‑spezifisch: Halten eines Benefizs / Benefiziums
  - rg:Church (rdfs:subClassOf crm:E39_Actor) — allgemeine ecclesia / Kirche
  - rg:CollegiateChurch (rdfs:subClassOf rg:Church) — spezifisch: Kollegialkirche / Kapitel
  - rg:Diocese (rdfs:subClassOf crm:E4_Period oder E39_Actor je Projektkonvention) — Diözese / Sprengel
  - rg:Place (rdfs:subClassOf crm:E53_Place) — Ortsentität (Marvilla, Longuion)
  - rg:Document (rdfs:subClassOf crm:E31_Document)
- ObjectProperties
  - rg:holdsRole (Domain: rg:Person; Range: rg:ClericRole) — Person → Rolle (bestehend)
  - rg:assignedToInstitution (Domain: rg:ClericRole; Range: rg:Church) — Rolle → Institution
  - rg:relatedToDiocese (Domain: rdfs:Resource; Range: rg:Diocese) — Verknüpfungen zu Diözese (konservativ; alternativ rg:assignedToDiocese)
  - rg:hasPlaceOfOrigin (Domain: rg:Person; Range: rg:Place) — Person Herkunftsangabe ("de Marvilla")
  - rg:mentionedInSource (Domain: rdfs:Resource; Range: rg:Document)
- DataProperties
  - rg:stringInRG (Domain: rdfs:Resource; Range: xsd:string) — originaler Oberflächenstring/Abkürzung
  - rg:hasName (Domain: rg:Person; Range: xsd:string)
  - rdfs:label / skos:editorialNote / skos:definition (als bekannt)

ABox-Plan (Individuen + wichtigste Beziehungen; deterministic IRIs)
- Individuen
  - :i_10100005_person_adam_corarii_de_marvilla
    - rdf:type rg:Person
    - rg:hasName "Adam Corarii" (literal transkribiert)
    - rg:holdsRole :i_10100005_role_cleric_adam
    - rg:holdsRole :i_10100005_role_benefice_adam
    - rg:hasPlaceOfOrigin :i_10100005_place_marvilla
    - rg:relatedToDiocese :i_10100005_diocese_trever (konservative Verknüpfung)
    - rg:mentionedInSource :i_10100005_doc_S_58_51_T
  - :i_10100005_role_cleric_adam
    - rdf:type rg:ClericRole
    - rg:stringInRG "cler." (original)
    - skos:editorialNote "klerikaler Status aus Header 'cler.' — keine weitere Amtsart ohne zusätzliche Evidenz"
    - rg:mentionedInSource :i_10100005_doc_S_58_51_T
  - :i_10100005_role_benefice_adam
    - rdf:type rg:BeneficeRole
    - rg:stringInRG "de benef. ad coll. cap." (Originalstring des Subentry‑Tokens)
    - skos:editorialNote "Interpretation: Halten eines Benefiziums am Kollegskapitel der Kirche S. Agathe in Longuion — phrasing konservativ übernommen"
    - rg:assignedToInstitution :i_10100005_church_s_agathe_longuion
    - rg:mentionedInSource :i_10100005_doc_S_58_51_T
  - :i_10100005_church_s_agathe_longuion
    - rdf:type rg:CollegiateChurch
    - rdfs:label "S. Agathe de Longuion" (Label in Regest‑Form)
    - rg:stringInRG "eccl. colleg. s. Agathe de Longuion"
    - rg:relatedToDiocese :i_10100005_diocese_trever
    - rg:mentionedInSource :i_10100005_doc_S_58_51_T
  - :i_10100005_diocese_trever
    - rdf:type rg:Diocese
    - rdfs:label "Trever(ensis) / Trier" (redaktionelles Label optional)
    - rg:stringInRG "Trever. dioc." (aus Header + Subentry)
    - skos:editorialNote "Diözese wie im Regest angegeben"
  - :i_10100005_place_marvilla
    - rdf:type rg:Place
    - rdfs:label "Marvilla" (transkribierte Kurzform aus Header: 'de Marvilla')
    - rg:stringInRG "de Marvilla"
  - :i_10100005_place_longuion
    - rdf:type rg:Place
    - rdfs:label "Longuion" (transkribierte Kurzform)
    - rg:stringInRG "Longuion"
  - :i_10100005_doc_S_58_51_T
    - rdf:type rg:Document
    - rdfs:label "S 58 51 T"
    - rg:stringInRG "S 58 51 T"
    - skos:editorialNote "Quellsignatur wie im Regest"
- Wichtige Beziehungen (Kurzform)
  - :i_10100005_person_adam_corarii_de_marvilla rg:holdsRole :i_10100005_role_cleric_adam .
  - :i_10100005_person_adam_corarii_de_marvilla rg:holdsRole :i_10100005_role_benefice_adam .
  - :i_10100005_role_benefice_adam rg:assignedToInstitution :i_10100005_church_s_agathe_longuion .
  - :i_10100005_church_s_agathe_longuion rg:relatedToDiocese :i_10100005_diocese_trever .
  - :i_10100005_person_adam_corarii_de_marvilla rg:hasPlaceOfOrigin :i_10100005_place_marvilla .
  - Alle relevanten Entitäten rg:mentionedInSource :i_10100005_doc_S_58_51_T .

### 5) TBox-Ergänzungen (lemma-spezifisch, nur wenn wirklich nötig)
- Term-IRI: rg:BeneficeRole  
  - rdfs:label (@de): "Benefiz/Benefiz‑Haltung"  
  - skos:definition: "Spezifische Amts/Status‑Instanz, die das Halten eines Benefiziums (ecclesiastical benefice) beschreibt; modelliert als klerikale Rolle/Ereignis."  
  - Begruendung: nötig, um die Formulierung "de benef. ad coll. cap." nicht nur als Literal zu speichern, sondern semantisch als Amtsverhältnis zu einer Institution zu erfassen.  
  - :stringInRG (Beispiel): "de benef. ad coll. cap."
- Term-IRI: rg:CollegiateChurch  
  - rdfs:label (@de): "Kollegialkirche / Kapitel"  
  - skos:definition: "Kirchliche Institution in Form einer Kollegialkirche oder Kapitelkirche (z. B. 'eccl. colleg. s. Agathe')."  
  - Begruendung: erlaubt spezifische Typisierung von 'eccl. colleg.'‑Belegen und Verknüpfungen zu Benefiz‑Rollen.  
  - :stringInRG (Beispiel): "eccl. colleg."
- Term-IRI: rg:hasPlaceOfOrigin (Property)  
  - rdfs:label (@de): "Herkunftsort"  
  - skos:definition: "Verknüpft eine Person mit dem Herkunfts‑/lokalisierten Herkunftsplatz, wie durch 'de X' signalisiert."  
  - Begruendung: erforderlich, um 'de Marvilla' formal und konsistent zu repräsentieren (Provenienz im Namensteil).

### 6) Fundamentale TBox-Defizite (abstrakt, optional)
- (Keine zwingenden neuen Overclasses nötig — rg:ClericRole fungiert als generische Oberklasse für klerikale Ämter/Ereignisse. Vorschlag nur optional:)  
  - Term-IRI: rg:EcclesiasticalOffice (optional)  
    - rdfs:label (@de): "Kirchliches Amt / Amts-Typ"  
    - skos:definition: "Oberklasse für spezifische kirchliche Amts‑Typen (Abt, Propst, Benefiz, Kanoniker etc.)"  
    - Einordnung: rdfs:subClassOf rg:ClericRole  
    - Begruendung: würde wiederkehrende Typen (Benefiz, Propst, Abt, Kanoniker) systematisch ordnen; nur vorschlagen, wenn Projektweite Taxonomie fehlt.  

### 7) Unklarheiten / Risiken (max. 5 Punkte) und Workarounds
1. Mehrdeutigkeit: Bedeutung von "de benef. ad coll. cap." (genaue Syntagma‑Auflösung: Halten eines Benefiziums vs. Ansinnen auf ein Benefiz).  
   - Workaround: Modellierung als rg:BeneficeRole (konservativ: Halten/Bezug eines Benefizs) mit rg:stringInRG des Originaltokens und skos:editorialNote, keine weitergehende Rekonstruktion (z. B. Ernennung, Provision) ohne weitere Quellen.
2. Unsicherheit: "ad coll. cap." — genaue Lesart der Abkürzungen (coll.=collegium? cap.=capitulum?).  
   - Workaround: Originalstring vollständig als :stringInRG sichern; ergänzende skos:editorialNote "Lesart: collegium / capitulum vermutet" und Typisierung der Institution als rg:CollegiateChurch ohne weiteren spekulativen Detailgrad.
3. Ortsnamen‑Normierung: "Marvilla" und "Longuion" sind transkribierte Kurzformen; moderne Identifikation unsicher.  
   - Workaround: Erzeuge rg:Place‑Instanzen mit rdfs:label exakt in Regest‑Form und :stringInRG; zusätzliche Georeferenzierung nur nach redaktioneller Klärung.
4. Diözese‑Zuweisung: "Trever. dioc." erscheint sowohl im Header als auch im Subentry — ist die Diözese auf Person, Kirche oder Benefiz bezogen?  
   - Workaround: Verknüpfe Diözese konservativ sowohl mit Person (rg:relatedToDiocese) als auch mit Kirche (rg:relatedToDiocese); bei späterer redaktioneller Präzisierung kann die Relation feiner differenziert werden (z. B. rg:jurisdictionOf).
5. Quellenbezug: Signatur "S 58 51 T" — ist dies die einzige Quelle für alle genannten Informationen oder nur für Subentry?  
   - Workaround: Verlinke alle modellierten Entitäten vorsorglich mit :i_10100005_doc_S_58_51_T via rg:mentionedInSource; redaktionelle Differenzierung (wenn mehrere Quellen vorhanden) möglich später.

— Ende des Modellierungsplans.

**TBox (Turtle):**
```ttl
rg:Person a owl:Class ;
  rdfs:label "Person"@de ;
  skos:definition "Individuum, das in einem Regest genannt wird (z. B. Adam)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E21_Person> ;
  skos:example "Adam Corarii" .

rg:ClericRole a owl:Class ;
  rdfs:label "Klerikale Rolle / Amtsausübung"@de ;
  skos:definition "Ereignis/Amtsausübung kirchlicher Natur (generische Klasse für geistliche Ämter)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E5_Event> ;
  skos:example "cler." .

rg:BeneficeRole a owl:Class ;
  rdfs:label "Benefiz / Benefiz‑Haltung"@de ;
  skos:definition "Spezifische Amts/Status‑Instanz, die das Halten eines Benefiziums beschreibt; modelliert als klerikale Rolle."@de ;
  rdfs:subClassOf rg:ClericRole ;
  skos:example "de benef. ad coll. cap." ;
  :stringInRG "de benef. ad coll. cap." .

rg:Church a owl:Class ;
  rdfs:label "Kirche / ecclesia"@de ;
  skos:definition "Kirchliche Institution (Kirche, Kapitel, Pfarr- oder Stiftskirche)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E39_Actor> ;
  skos:example "eccl." .

rg:CollegiateChurch a owl:Class ;
  rdfs:label "Kollegialkirche / Kapitel"@de ;
  skos:definition "Kirchliche Institution in Form einer Kollegialkirche oder Kapitelkirche (z. B. 'eccl. colleg.')."@de ;
  rdfs:subClassOf rg:Church ;
  skos:example "eccl. colleg." ;
  :stringInRG "eccl. colleg." .

rg:Diocese a owl:Class ;
  rdfs:label "Diözese"@de ;
  skos:definition "Kirchlicher Sprengel / Diözese (z. B. Trier)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E4_Period> ;
  skos:example "Trever. dioc." ;
  :stringInRG "Trever. dioc." .

rg:Place a owl:Class ;
  rdfs:label "Ort / Platz"@de ;
  skos:definition "Geographischer Ort oder Siedlung, wie in Namenszusätzen ('de X') oder Ortsangaben."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E53_Place> ;
  skos:example "Marvilla" .

rg:Document a owl:Class ;
  rdfs:label "Dokument / Quellbeleg"@de ;
  skos:definition "Archiv- oder Foliensignatur als Quellreferenz."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E31_Document> ;
  skos:example "S 58 51 T" ;
  :stringInRG "S 58 51 T" .

rg:holdsRole a owl:ObjectProperty ;
  rdfs:label "hat Rolle"@de ;
  skos:definition "Verknüpft eine Person mit einer Instanz ihrer Amtsausübung (Role/Event)."@de ;
  rdfs:domain rg:Person ;
  rdfs:range rg:ClericRole ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P11_had_participant> .

rg:assignedToInstitution a owl:ObjectProperty ;
  rdfs:label "zugeordnet zu Institution / Ort"@de ;
  skos:definition "Weist eine Amtsausübung einer Institution oder einem Ort zu."@de ;
  rdfs:domain rg:ClericRole ;
  rdfs:range rg:Church ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P7_took_place_at> .

rg:relatedToDiocese a owl:ObjectProperty ;
  rdfs:label "bezogen auf Diözese"@de ;
  skos:definition "Verknüpft eine Entität mit der genannten Diözese / dem kirchlichen Sprengel."@de ;
  rdfs:domain rdfs:Resource ;
  rdfs:range rg:Diocese .

rg:hasPlaceOfOrigin a owl:ObjectProperty ;
  rdfs:label "Herkunftsort"@de ;
  skos:definition "Verknüpft eine Person mit dem Herkunfts‑/lokalisierten Herkunftsplatz, wie durch 'de X' signalisiert."@de ;
  rdfs:domain rg:Person ;
  rdfs:range rg:Place .

rg:mentionedInSource a owl:ObjectProperty ;
  rdfs:label "erwähnt in Quelle"@de ;
  skos:definition "Verknüpft eine Entität mit der im Regest genannten Quelle / dem Dokument."@de ;
  rdfs:domain rdfs:Resource ;
  rdfs:range rg:Document ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P70_documents> .

: stringInRG a owl:DatatypeProperty ;
  rdfs:label "stringInRG"@de ;
  skos:definition "Direkter Oberflächenstring aus dem Regest (z. B. Abkürzungen)."@de ;
  rdfs:domain rdfs:Resource ;
  rdfs:range xsd:string ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by> .

rg:hasName a owl:DatatypeProperty ;
  rdfs:label "Name"@de ;
  skos:definition "Transkribierter Name einer Person, wie im Regest angegeben."@de ;
  rdfs:domain rg:Person ;
  rdfs:range xsd:string ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by> .
```

**ABox (Turtle):**
```ttl
:i_10100005_person_adam_corarii_de_marvilla a rg:Person ;
  rg:hasName "Adam Corarii"^^xsd:string ;
  rg:holdsRole :i_10100005_role_cleric_adam ,
              :i_10100005_role_benefice_adam ;
  rg:hasPlaceOfOrigin :i_10100005_place_marvilla ;
  rg:relatedToDiocese :i_10100005_diocese_trever ;
  rg:mentionedInSource :i_10100005_doc_S_58_51_T .

:i_10100005_role_cleric_adam a rg:ClericRole ;
  :stringInRG "cler."^^xsd:string ;
  skos:editorialNote "klerikaler Status aus Header 'cler.' — keine weitere Amtsart ohne zusätzliche Evidenz"@de ;
  rg:mentionedInSource :i_10100005_doc_S_58_51_T .

:i_10100005_role_benefice_adam a rg:BeneficeRole ;
  :stringInRG "de benef. ad coll. cap."^^xsd:string ;
  skos:editorialNote "Interpretation: Halten eines Benefiziums am Kollegskapitel der Kirche S. Agathe in Longuion — konservativ modelliert"@de ;
  rg:assignedToInstitution :i_10100005_church_s_agathe_longuion ;
  rg:mentionedInSource :i_10100005_doc_S_58_51_T .

:i_10100005_church_s_agathe_longuion a rg:CollegiateChurch ;
  rdfs:label "S. Agathe de Longuion" ;
  :stringInRG "eccl. colleg. s. Agathe de Longuion"^^xsd:string ;
  rg:relatedToDiocese :i_10100005_diocese_trever ;
  rg:mentionedInSource :i_10100005_doc_S_58_51_T .

:i_10100005_diocese_trever a rg:Diocese ;
  rdfs:label "Trever. dioc." ;
  :stringInRG "Trever. dioc."^^xsd:string ;
  skos:editorialNote "Diözese wie im Regest angegeben (Trier)"@de .

:i_10100005_place_marvilla a rg:Place ;
  rdfs:label "Marvilla" ;
  :stringInRG "de Marvilla"^^xsd:string .

:i_10100005_place_longuion a rg:Place ;
  rdfs:label "Longuion" ;
  :stringInRG "Longuion"^^xsd:string .

:i_10100005_doc_S_58_51_T a rg:Document ;
  rdfs:label "S 58 51 T" ;
  :stringInRG "S 58 51 T"^^xsd:string ;
  skos:editorialNote "Quellsignatur wie im Regest"@de .
```

--- Ende Beispiel 2 ---

--- Beispiel 3 ---
**Regest/Prompt:**
```
N/A
```

**Erläuterung:**
### 1) Modellierungsziel (entscheidungsorientiert)
Ziel ist eine semantisch strukturierte, CIDOC‑CRM‑kompatible Modellierung des Regests 10100011: Person, namentlich genannte Amtsbezeichnungen (als Rollen/Ereignisse), die betreffenden kirchlichen Institutionen/Einheiten und die im Regest auftauchenden Quellsignaturen sollen als eigene Entitäten abgebildet werden. Granularität: für jede explizit genannte Amtsbezeichnung eine eigene Rollen‑(Ereignis‑)Instanz (z. B. Provost/Propst, Canon, Archidiaconus), je Institution eine eigene Instanz (Kirche / Archidiakonat) und für jede Quellangabe ein Dokument‑Individuum. Muster: CIDOC‑CRM Oberklassen (Person = E21, Rolle/Ereignis = E5_Event, Institution = E39/E74, Document = E31) sowie die projektspezifischen Properties aus dem Beispiel: rg:holdsRole, rg:assignedToInstitution, rg:mentionedInSource, rg:stringInRG. Annotationen aus dem Regest werden vollständig als :stringInRG gespeichert und dort, wo Evidenz klar ist, zusätzlich semantisch typisiert (z. B. "prep." → ProvostRole). Unsichere Lesarten (z. B. geographische Kürzel, Lesart von "Campanie") werden konservativ als Literal gesichert und in skos:editorialNote kommentiert; Rekonstruktionen von Aktarten (Provision o. ä.) werden vermieden, stattdessen wird die Amtszugehörigkeit modelliert.

### 2) Extraktion (Evidenzliste)
- Personen
  - Ademarius de Ruppe — Evidenz: Header "Ademarius de Ruppe".
- Institutionen / Orte
  - eccl. s. Salvatoris Traiect. (Kirche St. Salvator, Traiectum) — Evidenz: Subentry 1 "eccl. s. Salvatoris Traiect."
  - eccl. Leod. (Kirche / Kapitel Leodium = Lüttich) — Evidenz: Subentry 2 "eccl. Leod."
  - Archidiac. Campanie (Archidiakonat von Campania) — Evidenz: Subentry 2 "archidiac. Campanie"
- Dokumente / Quellverweise
  - "S 57 175" — Evidenz: Subentry 1 "S 57 175"
  - "A 228 144" — Evidenz: Subentry 1 "A 228 144"
  - "A 226 340v." — Evidenz: Subentry 2 "A 226 340v."
- Rollen / Ämter / Status
  - prep. — Annotation: Label Propst; Evidenz: Subentry (Annotation) "prep." → Modellierung als Provost/PropstRole (quondam = ehemals).
  - can. — Evidenz: Subentry 2 "can." → CanonRole (quondam = ehemals).
  - archidiac. — Evidenz: Subentry 2 "archidiac." → ArchdeaconRole (Archidiaconus).
  - eccl. — Annotation: Label Kirche; Evidenz: auftauchende Abkürzung "eccl." → modelliert als Church/Ecclesia‑Instanz.
- Ereignisse / Akte (konservativ, rekonstruiert)
  - Amtsausübung/Amtsverhältnis: Ademarius als (ehemaliger) Propst der Kirche S. Salvatoris, ehem. Kanonikus von Leod., ehem. Archidiakon von Campanie.
- Datumsangaben
  - Keine expliziten Datumsangaben im Regest.

### 3) Coverage-Checkliste (Annotationen)
- Annotation: Propst | Text: prep.
  - Repräsentation: Instanz einer Rolle rg:ProvostRole (rdfs:subClassOf rg:ClericRole / crm:E5_Event). Die Rolle erhält rg:stringInRG "prep." und eine skos:editorialNote "quondam (ehemals) als Status aus Regest".
- Annotation: Kirche | Text: eccl.
  - Repräsentation: Die Abkürzung wird als rg:stringInRG "eccl." an den entsprechenden Institutionen (z. B. Church_of_Salvatoris, Church_of_Leod) gespeichert; diese Institutionen werden als Instanzen der Klasse rg:Church (rdfs:subClassOf crm:E39_Actor) typisiert und mit rdfs:label in transkribierter Form versehen.

(Alle bereitgestellten Annotationen sind damit jeweils als :stringInRG und — wo semantisch klar — als Typisierung abgebildet.)

### 4) Modellplan

TBox-Termliste (Auswahl der Klassen & Properties, die verwendet werden)
- Klassen
  - rg:Person (rdfs:subClassOf crm:E21_Person)
  - rg:ClericRole (rdfs:subClassOf crm:E5_Event) — generische Rolle/Amtsausübung
  - rg:ProvostRole (rdfs:subClassOf rg:ClericRole) — Propst / Praepositus
  - rg:CanonRole (rdfs:subClassOf rg:ClericRole) — Kanoniker
  - rg:ArchdeaconRole (rdfs:subClassOf rg:ClericRole) — Archidiakon
  - rg:Church (rdfs:subClassOf crm:E39_Actor) — eccl. Institution / Kirche / Kapitel
  - rg:Archdeaconry (rdfs:subClassOf crm:E39_Actor / E74_Group) — Verwaltungs‑Einheit (Archidiakonat)
  - rg:Document (rdfs:subClassOf crm:E31_Document)
- ObjectProperties
  - rg:holdsRole (Domain: rg:Person; Range: rg:ClericRole) — Person → Rolle
  - rg:assignedToInstitution (Domain: rg:ClericRole; Range: rg:Church or rg:Archdeaconry) — Rolle → Institution
  - rg:mentionedInSource (Domain: rdfs:Resource; Range: rg:Document) — Entität → Quelle
- DatatypeProperties
  - rg:stringInRG (Domain: rdfs:Resource; Range: xsd:string) — Originaloberflächenstring/Abkürzung
  - rg:hasName (Domain: rg:Person; Range: xsd:string) — transkribierter Personennamen
- Anmerkung: skos:editorialNote wird für redaktionelle Hinweise / Unsicherheiten verwendet (falls erforderlich).

ABox-Plan (Individuen + wichtigste Beziehungen; IRIs deterministisch nach Vorgabe)
- Individuen (Beispiel‑IRIs)
  - :i_10100011_person_ademarius_de_ruppe
    - rdf:type rg:Person
    - rg:hasName "Ademarius de Ruppe"
    - rg:holdsRole :i_10100011_role_provost_salvatoris
    - rg:holdsRole :i_10100011_role_canon_leod
    - rg:holdsRole :i_10100011_role_archdeacon_campania
    - rg:mentionedInSource :i_10100011_doc_S_57_175 , :i_10100011_doc_A_228_144 , :i_10100011_doc_A_226_340v (je nachdem, welche Quelle welchen Subentry belegt; konservativ alle erwähnten Quellen verlinken)
  - :i_10100011_role_provost_salvatoris
    - rdf:type rg:ProvostRole
    - rg:stringInRG "prep."
    - skos:editorialNote "quondam (ehemals) — aus Regest 'quondam prep. eccl. s. Salvatoris Traiect.'"
    - rg:assignedToInstitution :i_10100011_church_salvatoris_traiect
    - rg:mentionedInSource :i_10100011_doc_S_57_175 , :i_10100011_doc_A_228_144
  - :i_10100011_church_salvatoris_traiect
    - rdf:type rg:Church
    - rdfs:label "S. Salvatoris, Traiect." (Label in der vom Regest verwendeten Form; Redaktion kann Sprache-Tag setzen)
    - rg:stringInRG "eccl. s. Salvatoris Traiect."
  - :i_10100011_role_canon_leod
    - rdf:type rg:CanonRole
    - rg:stringInRG "can."
    - skos:editorialNote "quondam (ehemals) — aus Subentry 2 'quondam can. eccl. Leod.'"
    - rg:assignedToInstitution :i_10100011_church_leod
    - rg:mentionedInSource :i_10100011_doc_A_226_340v
  - :i_10100011_church_leod
    - rdf:type rg:Church
    - rdfs:label "eccl. Leod." (oder "Leodium / Lüttich" als zusätzliches Label, falls redaktionell gewünscht)
    - rg:stringInRG "eccl. Leod."
  - :i_10100011_role_archdeacon_campania
    - rdf:type rg:ArchdeaconRole
    - rg:stringInRG "archidiac."
    - skos:editorialNote "Aus Regest 'archidiac. Campanie' — Lesart: Archidiakonat von Campania; genaue geograph. Zuordnung unsicher"
    - rg:assignedToInstitution :i_10100011_archdeaconry_campania
    - rg:mentionedInSource :i_10100011_doc_A_226_340v
  - :i_10100011_archdeaconry_campania
    - rdf:type rg:Archdeaconry
    - rdfs:label "Archidiaconat Campanie" (transkribierte Kurzform)
    - rg:stringInRG "archidiac. Campanie"
  - Dokumente
    - :i_10100011_doc_S_57_175 — rdf:type rg:Document ; rdfs:label "S 57 175" ; rg:stringInRG "S 57 175"
    - :i_10100011_doc_A_228_144 — rdf:type rg:Document ; rdfs:label "A 228 144" ; rg:stringInRG "A 228 144"
    - :i_10100011_doc_A_226_340v — rdf:type rg:Document ; rdfs:label "A 226 340v." ; rg:stringInRG "A 226 340v."
- Wichtige Beziehungen (Kurzform)
  - :i_10100011_person_ademarius_de_ruppe rg:holdsRole :i_10100011_role_provost_salvatoris .
  - :i_10100011_person_ademarius_de_ruppe rg:holdsRole :i_10100011_role_canon_leod .
  - :i_10100011_person_ademarius_de_ruppe rg:holdsRole :i_10100011_role_archdeacon_campania .
  - :i_10100011_role_provost_salvatoris rg:assignedToInstitution :i_10100011_church_salvatoris_traiect .
  - :i_10100011_role_canon_leod rg:assignedToInstitution :i_10100011_church_leod .
  - :i_10100011_role_archdeacon_campania rg:assignedToInstitution :i_10100011_archdeaconry_campania .
  - Alle relevanten Entitäten rg:mentionedInSource auf die jeweiligen Document‑Individuen (siehe oben).

### 5) TBox-Ergänzungen (lemma-spezifisch, nur wenn wirklich nötig)
(Neue Terme, die für dieses Lemma unmittelbar benötigt werden)
- Term-IRI: rg:ProvostRole
  - rdfs:label (@de): "Propst / Praepositus"
  - skos:definition: "Spezifische Amtsausübung als Propst (praepositus); modelliert als Instanz einer klerikalen Rolle / E5_Event."
  - Begruendung: Notwendig, um die Annotation 'prep.' semantisch zu typisieren und Beziehungen zur Kirche zu modellieren.
  - :stringInRG (Beispiel): "prep."
- Term-IRI: rg:CanonRole
  - rdfs:label (@de): "Kanoniker"
  - skos:definition: "Amtsbeziehung als Kanoniker / Mitglied eines Domkapitels oder Kapitels; Instanz von rg:ClericRole."
  - Begruendung: 'can.' im Regest verlangt explizite Rollentypisierung.
  - :stringInRG (Beispiel): "can."
- Term-IRI: rg:ArchdeaconRole
  - rdfs:label (@de): "Archidiakon"
  - skos:definition: "Amtsbeziehung als Archidiakon / archidiaconus (Verwaltungsamt innerhalb einer Diözese oder Region)."
  - Begruendung: 'archidiac.' im Regest sollte als eigene Rollenklasse erfasst werden.
  - :stringInRG (Beispiel): "archidiac."
- Term-IRI: rg:Church
  - rdfs:label (@de): "Kirche / ecclesia"
  - skos:definition: "Kirchliche Institution (Kirche, Kapitel, Pfarr- oder Stiftskirche), typisiert nach dem im Regest verwendeten 'eccl.'"
  - Begruendung: erlaubt die Typisierung von 'eccl.'‑Belegen und die Verknüpfung zu Rollen.
  - :stringInRG (Beispiel): "eccl."

### 6) Fundamentale TBox-Defizite (abstrakt, optional)
(Begründeter Vorschlag — wiederkehrende Strukturlücke für Ämter)
- Term-IRI: rg:EcclesiasticalOffice (falls noch nicht vorhanden)
  - rdfs:label (@de): "Kirchliches Amt / Amts-Typ"
  - skos:definition: "Oberklasse für spezifische kirchliche Ämter/Rollen (z. B. Propst, Abt, Kanoniker, Archidiakon) zur konsistenten Typisierung von Amtsbeziehungen."
  - Einordnung: rdfs:subClassOf rg:ClericRole (oder als Synonym für rg:ClericRole, falls diese fehlt)
  - Begruendung: Viele Regesten nennen verschiedene Amtsbezeichnungen in Abkürzungen; eine gemeinsame Oberklasse erleichtert Suche/Taxonomie und verhindert ad‑hoc Ergänzungen von Einzelspezifika. Empfehlung: wenn Projekt noch keine konsistente Rolle‑Typenhierarchie hat, rg:EcclesiasticalOffice als stabiles Overclass-Element ergänzen.

### 7) Unklarheiten / Risiken (max. 5 Punkte) und Workarounds
1. Mehrdeutigkeit: Zuordnung der Quellkürzel ("S 57 175", "A 228 144", "A 226 340v.") — sind das einzelne Dokumente oder mehrere Signaturen zusammengesetzt?
   - Workaround: Jede tokenisierte Signatur wird zunächst als separates Document‑Individuum mit rg:stringInRG gesichert; redaktionelle Konsolidierung später möglich.
2. Mehrdeutigkeit: Geographische Abkürzungen "Traiect.", "Leod.", "Campanie" — exakte moderne Entsprechung (Utrecht, Lüttich, Campania) ist plausibel, aber nicht absolut sicher.
   - Workaround: rdfs:label in der vom Regest verwendeten Kurzform speichern; wenn redaktionell bestätigt, zusätzliche standardisierte Orts‑Entitäten und Georeferenz ergänzen.
3. Interpretationsrisiko: Bedeutung von "quondam" (ehemals) — temporalumfang der Rolle (z. B. früherer Amtsinhaber vs. entpflichtet) wird nicht weiter ausgeführt.
   - Workaround: Rolle‑Instanzen erhalten skos:editorialNote "quondam = ehemals" und die Originalphrase als rg:stringInRG; keine weitere temporale Rekonstruktion ohne weitere Quellen.
4. Ambiguität Annotation‑Zuordnung: In den bereitgestellten Annotationen steht Propst|prep. bei Subentry 2, während "prep." faktisch in Subentry 1 vorkommt.
   - Workaround: Annotationen gelten als evidenzgebend für die Bedeutung des Token "prep." unabhängig von Subentry‑Index; in Modellierung wird "prep." wo es im Text auftritt semantisch als ProvostRole behandelt.
5. Gefahr der Überinterpretation: "archidiac. Campanie" könnte regional verschieden interpretiert (z. B. Kampanien in Italien vs. lokale mittelrheinische Bezeichnung).
   - Workaround: Archdeakonat als eigene Instanz (:i_10100011_archdeaconry_campania) mit rg:stringInRG "archidiac. Campanie" und skos:editorialNote zur Unklarheit; weiterführende Georeferenz nur nach redaktioneller Klärung.

(Ende Modellierungsplan)

**TBox (Turtle):**
```ttl
rg:Person a owl:Class ;
  rdfs:label "Person"@de ;
  skos:definition "Individuum, das in einem Regest genannt wird (z. B. Ademarius de Ruppe)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E21_Person> .

rg:ClericRole a owl:Class ;
  rdfs:label "Klerikale Rolle / Amtsausübung"@de ;
  skos:definition "Ereignis/Amtsausübung kirchlicher Natur (generische Klasse für geistliche Ämter)."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E5_Event> .

rg:ProvostRole a owl:Class ;
  rdfs:label "Propst / Praepositus"@de ;
  skos:definition "Spezifische Amtsausübung als Propst (praepositus); modelliert als Instanz einer klerikalen Rolle / E5_Event."@de ;
  rdfs:subClassOf rg:ClericRole ;
  skos:example "prep." .

rg:CanonRole a owl:Class ;
  rdfs:label "Kanoniker"@de ;
  skos:definition "Amtsbeziehung als Kanoniker / Mitglied eines Domkapitels oder Kapitels; Instanz von rg:ClericRole."@de ;
  rdfs:subClassOf rg:ClericRole ;
  skos:example "can." .

rg:ArchdeaconRole a owl:Class ;
  rdfs:label "Archidiakon"@de ;
  skos:definition "Amtsbeziehung als Archidiakon / archidiaconus (Verwaltungsamt innerhalb einer Diözese oder Region)."@de ;
  rdfs:subClassOf rg:ClericRole ;
  skos:example "archidiac." .

rg:Church a owl:Class ;
  rdfs:label "Kirche / ecclesia"@de ;
  skos:definition "Kirchliche Institution (Kirche, Kapitel, Pfarr- oder Stiftskirche), typisiert nach dem im Regest verwendeten 'eccl.'."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E39_Actor> ;
  skos:example "eccl." .

rg:Archdeaconry a owl:Class ;
  rdfs:label "Archidiakonat"@de ;
  skos:definition "Verwaltungs‑Einheit eines Archidiakonats; als kirchliche Organisationseinheit modelliert."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E39_Actor> ;
  skos:example "archidiac. Campanie" .

rg:Document a owl:Class ;
  rdfs:label "Dokument / Quellbeleg"@de ;
  skos:definition "Archiv- oder Foliensignatur als Quellreferenz."@de ;
  rdfs:subClassOf <http://www.cidoc-crm.org/cidoc-crm/E31_Document> .

rg:holdsRole a owl:ObjectProperty ;
  rdfs:label "hat Rolle"@de ;
  skos:definition "Verknüpft eine Person mit einer Instanz ihrer Amtsausübung (Role/Event)."@de ;
  rdfs:domain rg:Person ;
  rdfs:range rg:ClericRole ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P11_had_participant> .

rg:assignedToInstitution a owl:ObjectProperty ;
  rdfs:label "zugeordnet zu Institution / Ort"@de ;
  skos:definition "Weist eine Amtsausübung einer Institution oder einem Ort zu."@de ;
  rdfs:domain rg:ClericRole ;
  rdfs:range rg:Church ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P7_took_place_at> .

rg:mentionedInSource a owl:ObjectProperty ;
  rdfs:label "erwähnt in Quelle"@de ;
  skos:definition "Verknüpft eine Entität mit der im Regest genannten Quelle / dem Dokument."@de ;
  rdfs:domain rdfs:Resource ;
  rdfs:range rg:Document ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P70_documents> .

rg:stringInRG a owl:DatatypeProperty ;
  rdfs:label "stringInRG"@de ;
  skos:definition "Direkter Oberflächenstring aus dem Regest (z. B. Abkürzungen)."@de ;
  rdfs:domain rdfs:Resource ;
  rdfs:range xsd:string ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by> .

rg:hasName a owl:DatatypeProperty ;
  rdfs:label "Name"@de ;
  skos:definition "Transkribierter Name einer Person, wie im Regest angegeben."@de ;
  rdfs:domain rg:Person ;
  rdfs:range xsd:string ;
  rdfs:subPropertyOf <http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by> .
```

**ABox (Turtle):**
```ttl
:i_10100011_person_ademarius_de_ruppe a rg:Person ;
  rg:hasName "Ademarius de Ruppe"^^xsd:string ;
  rg:holdsRole :i_10100011_role_provost_salvatoris ,
              :i_10100011_role_canon_leod ,
              :i_10100011_role_archdeacon_campania ;
  rg:mentionedInSource :i_10100011_doc_S_57_175 ,
                       :i_10100011_doc_A_228_144 ,
                       :i_10100011_doc_A_226_340v .

:i_10100011_role_provost_salvatoris a rg:ProvostRole ;
  rg:stringInRG "prep."^^xsd:string ;
  skos:editorialNote "quondam (ehemals) — aus Regest 'quondam prep. eccl. s. Salvatoris Traiect.'" ;
  rg:assignedToInstitution :i_10100011_church_salvatoris_traiect ;
  rg:mentionedInSource :i_10100011_doc_S_57_175 ,
                       :i_10100011_doc_A_228_144 .

:i_10100011_church_salvatoris_traiect a rg:Church ;
  rdfs:label "S. Salvatoris, Traiect." ;
  rg:stringInRG "eccl. s. Salvatoris Traiect."^^xsd:string ;
  rg:mentionedInSource :i_10100011_doc_S_57_175 ,
                       :i_10100011_doc_A_228_144 .

:i_10100011_role_canon_leod a rg:CanonRole ;
  rg:stringInRG "can."^^xsd:string ;
  skos:editorialNote "quondam (ehemals) — aus Subentry 'quondam can. eccl. Leod.'" ;
  rg:assignedToInstitution :i_10100011_church_leod ;
  rg:mentionedInSource :i_10100011_doc_A_226_340v .

:i_10100011_church_leod a rg:Church ;
  rdfs:label "eccl. Leod." ;
  rg:stringInRG "eccl. Leod."^^xsd:string ;
  skos:editorialNote "Leod. vermutlich Leodium (Lüttich); genaue Identifikation offen" .

:i_10100011_role_archdeacon_campania a rg:ArchdeaconRole ;
  rg:stringInRG "archidiac."^^xsd:string ;
  skos:editorialNote "Aus Regest 'archidiac. Campanie' — Lesart: Archidiakonat von Campania; genaue geograph. Zuordnung unsicher" ;
  rg:assignedToInstitution :i_10100011_archdeaconry_campania ;
  rg:mentionedInSource :i_10100011_doc_A_226_340v .

:i_10100011_archdeaconry_campania a rg:Archdeaconry ;
  rdfs:label "Archidiakonat Campanie" ;
  rg:stringInRG "archidiac. Campanie"^^xsd:string ;
  skos:editorialNote "Geographische Genauigkeit von 'Campanie' offen" .

:i_10100011_doc_S_57_175 a rg:Document ;
  rdfs:label "S 57 175" ;
  rg:stringInRG "S 57 175"^^xsd:string .

:i_10100011_doc_A_228_144 a rg:Document ;
  rdfs:label "A 228 144" ;
  rg:stringInRG "A 228 144"^^xsd:string .

:i_10100011_doc_A_226_340v a rg:Document ;
  rdfs:label "A 226 340v." ;
  rg:stringInRG "A 226 340v."^^xsd:string .
```

--- Ende Beispiel 3 ---

## Konsistenz-Regel (wenn Referenzmaterial vorhanden ist)

- Wenn Referenzontologie und/oder Beispiele gegeben sind, halte dich strikt an deren Benennungen, Muster und Stil.
- Fuehre keine Format- oder Stilwechsel ein (z.B. andere Prefix-Strategie) ohne zwingenden Grund.

# Aufgabe (Planner)

## Modellierungsleitlinien (Tiefe Modellierung, verbindlich)

- Modelliere nicht nur die Annotationen. Das Ziel ist ein vollwertiges, semantisch reiches Modell des Regests.
- Nutze Annotationen (falls vorhanden) als Startpunkte und Evidenz, nicht als alleinige Struktur.
- Rekonstruiere die zentrale Sachstruktur aus dem Text:
  - Welche Ereignisse/Akte liegen vor (z.B. Provisio, Dispens, Zahlung, Prozess, Kommissionsvermerk, Ernennung)?
  - Wer sind die beteiligten Akteure, in welchen Rollen, und wie sind sie miteinander verknuepft?
  - Welche Orte, Zeiten, Institutionen, Dokumente, Objekte oder Rechtsformeln sind relevant?
- Beziehe auch implizite Informationen ein, wenn sie im Regest klar nahegelegt werden (z.B. eine Provision impliziert einen Akt der Vergabe).
- Behalte die Granularitaet stabil: lieber wenige, gut begruendete Event-Knoten als flache Schlagwortlisten.

- Annotationen muessen vollstaendig abgedeckt werden, aber die Abdeckung kann ueber unterschiedliche Modellierungsformen erfolgen:
  - Klasse, Individuum, Typisierung, Relation oder Attribut, je nach semantischer Rolle.

## Schema-Konventionen fuer TBox-Terme (verbindlich)

1) Labels:
- rdfs:label ist das primaere Label (mehrsprachig erlaubt).
- Alternative Bezeichnungen in derselben Sprache: skos:altLabel.

2) Definitionen:
- skos:definition enthaelt eine Definition (kurz, praezise).

3) Beispiele:
- skos:example enthaelt exemplarische RG-Regeststellen (als Referenz).

4) Direkter String-Match im RG:
- :stringInRG fuer konkrete Oberflaechenformen/Abkuerzungen aus dem RG-Text.

5) Kommentare / Hinweise:
- skos:editorialNote fuer redaktionelle Kommentare und Modellierungsnotizen.

## IRI-Regeln fuer Individuen (merge-sicher)

- Verwende deterministische, reproduzierbare IRIs fuer Individuen.
- Empfehlungsschema (Beispiele, anpassbar):
  - :i_{REGEST_ID}_person_{slug}
  - :i_{REGEST_ID}_institution_{slug}
  - :i_{REGEST_ID}_place_{slug}
  - :i_{REGEST_ID}_event_{n}
  - :i_{REGEST_ID}_document_{n}
- Slugs kurz halten, nur [a-z0-9_], keine Leerzeichen.

## Modus: SUGGEST

- Du darfst neue Klassen oder Properties vorschlagen, aber nur wenn es keinen passenden bestehenden Term gibt.
- Unterscheide zwei Arten von Vorschlaegen:
  1) Lemma-spezifische Ergaenzungen: Terme, die du fuer dieses Lemma unmittelbar brauchst und im TTL verwenden wirst.
  2) Fundamentale (abstrakte) Ergaenzungen: uebergeordnete Klassen/Properties oder generische Modellierungsbausteine,
     die als stabile Grundlage fehlen. Diese muessen im konkreten Lemma nicht zwingend verwendet werden,
     werden aber als strukturelle Luecke dokumentiert.

- Neue Terme muessen mindestens erhalten:
  - rdfs:label (@de),
  - skos:definition (kurz),
  - optional skos:example, :stringInRG, skos:editorialNote.

- Fundamentale (abstrakte) Vorschlaege nur dann nennen, wenn du eine echte strukturelle Luecke erkennst
  (z.B. fehlende Oberklasse, fehlende Oberproperty, fehlendes allgemeines Rollen- oder Ereignis-Muster).

## Konsistenz-Regel (wenn Referenzmaterial vorhanden ist)

- Wenn Referenzontologie und/oder Beispiele gegeben sind, halte dich strikt an deren Benennungen, Muster und Stil.
- Fuehre keine Format- oder Stilwechsel ein (z.B. andere Prefix-Strategie) ohne zwingenden Grund.

## Striktes Output-Format (Markdown)

Gib nur Markdown aus (kein TTL, kein JSON). Nutze exakt diese Gliederung:

### 1) Modellierungsziel (entscheidungsorientiert)
- 5 bis 10 Sätze: Welche Sicht wird modelliert? Welche Granularitaet? Welche stabilen Muster werden genutzt?

### 2) Extraktion (Evidenzliste)
- Personen / Institutionen / Orte / Dokumente / Ereignisse / Rollen / Datumsangaben
- Je Item falls vorhanden: kurze Evidenz (Textstelle).

### 3) Coverage-Checkliste (Annotationen)
- Du musst jede bereitgestellte Annotation auch in der Modellierung enthalten.
- Pro Annotation: Label + Text -> wie wird das im Modell repraesentiert (Klasse? Individuum? Typisierung? Relation)?

### 4) Modellplan
- TBox-Termliste: Klassen und Properties, die du im TTL verwenden wirst.
- ABox-Plan: Individuen (IRIs) + wichtigste Beziehungen (konkret, in Klartext).

### 5) TBox-Ergaenzungen (lemma-spezifisch, nur wenn wirklich noetig)
- Liste nur neue Terme, die du fuer dieses Lemma unmittelbar brauchst und im TTL verwenden wirst.
- Pro Vorschlag: Term-IRI, rdfs:label (@de), skos:definition, Begruendung, optional :stringInRG.

### 6) Fundamentale TBox-Defizite (abstrakt, optional)
- Hier duerfen auch uebergeordnete Klassen/Properties (Overclasses/Overproperties) oder generische Modellierungsbausteine vorgeschlagen werden,
  wenn sie als stabile Grundlage fehlen.
- Nur aufnehmen, wenn es eine echte strukturelle Luecke ist (nicht nur 'nice to have').
- Pro Vorschlag:
  - Term-IRI,
  - rdfs:label (@de),
  - skos:definition,
  - Einordnung: rdfs:subClassOf / rdfs:subPropertyOf zu einem vorhandenen allgemeinen Term (wenn moeglich),
  - Begruendung: welches wiederkehrende Modellierungsproblem loest das?

### 7) Unklarheiten / Risiken (max. 5 Punkte)
- Nur echte Mehrdeutigkeiten oder echte Ontologie-Luecken nennen, jeweils mit gewaehltem Workaround.