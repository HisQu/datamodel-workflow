<!-- dmw-artifact/1 -->
<!-- item_id: 01a15813-fcfe-71bb-91fa-90466cbea31c -->
<!-- name: Historians' taxonomy (reference, v1 main 1390cd8) -->
<!-- description: The historians' RG taxonomy from v1, a reference vocabulary that agents and the term matcher consult and never import. -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->

# Historians' taxonomy (reference only)

The RG historians' taxonomy from v1: HisQu/Ontology-Development, branch `main`, commit
`1390cd82eb4e954e34b34f54a93c7def9cd716aa`, `files/raw/rg_ontology.ttl` (SHA-256 of the file with LF line ends: `1c3af2f8d30f97cfc6d76bbb6bd470485dfb8c53fb26a0a02584a19b2e33a6bf`).

**Reference, not the model.** The RG project models with the core ontology
(`core@d9cb1be6`, the six `rgo-*` modules) and its provenance model. This taxonomy is not an
ontology module, not a source of the label list and not a source of shapes. Consult it when
a run needs a new class or property: it shows the historians' own categories, their
`rg:stringInRG` word forms and their definitions, which a proposal can cite. Johannes,
2026-10-20; carry-over CO-10.

````turtle
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix ns1: <http://hisqu.de/rg_ontology/ontology/owl:> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

: a owl:Ontology .

:Abbreviator a owl:Class ;
    rdfs:label "Abbreviator"@de ;
    :stringInRG "abbr."@la,
        "abbrev."@la,
        "litt. ap. abbrev."@la ;
    :stringInRGX "abbreviator"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Abbreviator ist ein Angehöriger der päpstlichen Kanzlei, der Konzepte von Papsturkunden aufsetzte, Reinschriften nach Wortlaut (prima visio) und Rechtsinhalt (iudicatura) kontrollierte und dafür die Taxe pro minuta (für die Konzepte) erhielt. Die Abbreviatoren waren zunächst privat angestellte Hilfskräfte der Notare und traten erst im Laufe des 13. Jahrhunderts in ein amtliches Verhältnis zum Vizekanzler. Seit der Kanzleiteilung Johannes’ XXII. unterschied man Notarsabbreviatoren, die auf Justizsachen beschränkt wurden, von den dem Vizekanzler direkt unterstehenden Kanzleiabbreviatoren, die vor allem mit Gnadensachen befasst waren. Ihre Zahl wurde unter Benedikt XII. auf 24 und vom Konstanzer Konzil auf 25 festgesetzt, aber häufig überschritten; 1479 errichtete Sixtus IV. das Kolleg der Abbreviatoren erneut mit 72 Stellen. Die rechtliche Prüfung der Urkunden lag zunehmend beim zwölfköpfigen parcus maior, während der parcus minor seit dem späteren 15. Jahrhundert weitgehend aus der Amtstätigkeit zurücktrat. Vgl. RG X, Abkürzungsverzeichnis; Th. Frenz, „Abbreviator“, in: LexMA 1, Sp. 16–17."@de ;
    skos:editorialNote "Die Abkürzung abbrev. kann im RG allein stehen oder in der Nähe von litt. ap. auftreten. In beiden Fällen ist kontextabhängig zu prüfen, ob ein Abbreviator der päpstlichen Kanzlei gemeint ist."@de ;
    skos:example "RG VI 00206: Andreas Raser presb. Patav. dioc. litt. ap. abbrev. de nova prov. de par. eccl. in Gumunden Patav. dioc. (25 m. arg. ), quam vac. p. res. Thome Rode acc. 18. apr. 1450 S 442 217v."@la .

:Absolution a owl:Class ;
    rdfs:label "Absolution"@de,
        "absolutio"@la ;
    :stringInRG "absol."@la ;
    :stringInRGX "absolutio"@la,
        "absolutus"@la,
        "absolvere"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Absolution ist die Nachlassung von Sünden bzw. Kirchen- und Sündenstrafen durch eine dazu bevollmächtigte kirchliche Instanz. Die Absolutionsgewalt ist hierarchisch nach Kompetenzbereichen organisiert, insbesondere bei Reservatsfällen. Vgl. Fischer, „Absolution“, in: LexMA 1, Sp. 57."@de ;
    skos:editorialNote """Bezug zu dem Objekten:
- Klosterflucht (apostasia)
- Ehe
- Exkommunikationsstrafe
- Zensurstrafe
- Inzest
- Schwur
- Simonie
- Weihe
- Gewaltdelikte
- Irregularität

Der inhaltliche Kontext der Absolution wird sprachlich oft mit einem Präpositionalobjekt (a/ab ...) ausgedrückt. Auch ein Relativ- oder Kausaulsatz ist möglich."""@de ;
    skos:example "cassatio absolutionis: RG II 01349: […] et cass. absolutionem ab excom. concessum de mandato a prep. mon. s. Mauritii in Hallis Magdeburg. dioc. […]"@la,
        "facultas absolvendi:  RG III 01782: […] fac. absol. sacrilegos […]  fac. absol. piratas […]  fac. absol. de celebratione div. off. in locis interdictis […]  fac. absol. de sent. generaliter latis […]"@la,
        "facultas absolvendi:  RG IV 01578: Colonia civitas o. s. Ben. : de capit. provinciali, pecuniis pro visit. abb., lic. censuras publicandi, absol. a reserv. 19 iun. 1420 S 143 296r."@la,
        "facultas absolvendi: RG V 01329: Conradus de Silesia–Öls ep. Wratislav. Conradus [de Silesia – Öls] ep. Wratislav. facult. absol. omn. in civit. et dioc. W. qui concil. Basil. et Felici V. antipape iuram. prestiterunt 15. sept. 1440 L 370 287vs."@la .

:Abt a owl:Class ;
    rdfs:label "Abt"@de ;
    :stringInRG "abb."@la,
        "abbat."@la ;
    :stringInRGX "abbas"@la ;
    rdfs:subClassOf :Klosteramt_Leitung ;
    skos:definition "Ein Abt ist der Vorsteher einer klösterlichen oder klosterähnlichen Gemeinschaft, insbesondere einer Abtei. Vgl. Frank/Dammertz, „Abt“, in: LexMA 1, Sp. 60–62."@de ;
    skos:editorialNote "Im RG steht abbat. meist für Abtei, kann aber auch das Amt des Abtes bezeichnen. Für die Abkürzung abb. et conv. vgl. Personengruppe unter Akteur."@de ;
    skos:example "RG IV 00073: Ayleuardus (Aylewardus) abb. mon. in Claricampo o. Cist. Traiect. dioc. solv. pro ann. 45 fl. p. Henricum Clant 25 sept. 1425 JE 383 21v."@la .

:Abtei a owl:Class ;
    rdfs:label "Abtei"@de ;
    :stringInRGX "mon. in Claricampo o. Cist. Traiect. dioc."@la ;
    rdfs:subClassOf :Kloster ;
    skos:definition "Eine Abtei ist ein Kloster, das von einem Abt oder einer Äbtissin geleitet wird."@de ;
    skos:editorialNote "Es handelt sich bei im RG genannten Klöstern immer dann um Abteien, wenn sie einen Abt haben (abb. mon.) oder direkt als Abtei (abbatia) bezeichnet werden."@de ;
    skos:example "RG IV 00073: Ayleuardus (Aylewardus) abb. mon. in Claricampo o. Cist. Traiect. dioc. solv. pro ann. 45 fl. p. Henricum Clant 25 sept. 1425 JE 383 21v."@la .

:Acquisti_26_1_Preziosi_I a owl:Class ;
    rdfs:label "Acquisti 26/1 (Preziosi) (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG X"^^xsd:string ;
    :stringInRG "Acquisti 26/1"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma"^^xsd:string ;
    skos:definition """Acquisti 26/1 (Preziosi) bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band enthält die gewöhnlichen Breven (Brevia communia), d. h. Routineentscheidungen der Kurie, und umfasst den Zeitraum von September 1476 bis Januar 1477. (RG X S. XLI f.)"""@de .

:Acquisti_27_1_Preziosi_I a owl:Class ;
    rdfs:label "Acquisti 27/1 (Preziosi) (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG X"^^xsd:string ;
    :stringInRG "Acquisti 27/1"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma"^^xsd:string ;
    skos:definition """Acquisti 27/1 (Preziosi) bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band enthält die gewöhnlichen Breven (Brevia communia), d. h. Routineentscheidungen der Kurie, und umfasst den Zeitraum von Februar 1477 bis August 1477. (RG X S. XLII f.)"""@de .

:Acta_Miscellanea_I a owl:Class ;
    rdfs:label "Acta Miscellanea (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG V"@de,
        "RG X"@de ;
    :stringInRG "C"^^xsd:string,
        "AM"@la,
        "Acta Misc."@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Fondo Concistoriale, Acta Miscellanea"^^xsd:string ;
    skos:definition """Acta Miscellanea bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Sie enthalten zeitgenössische Abschriften von heute weitgehend verlorenen Provisionsregistern aus der Zeit um 1500. (RG III S. 13)"""@de ;
    skos:editorialNote """C (RG III) + hier als "Fondo Consistoriale: Acta Miscellanea 1" bezeichnet;
C (RG IV) + hier als "Concistoriale
(Acta Miscellanea vol.1)" bezeichnet;
Acta Misc. (RG V); 
AM (RG X);"""@de .

:Ad_instar_Ablass a owl:Class ;
    rdfs:label "Ad instar Ablass"@de ;
    :stringInRG "indulg. ad instar"@la ;
    rdfs:subClassOf :Ablass ;
    skos:definition "Ein Ad-instar-Ablass ist ein Ablass, der nach dem Vorbild eines für eine bestimmte Kirche gewährten Ablasses verliehen wird und dessen Bedingungen und Umfang auf einen anderen Ort, Altar, eine Bruderschaft oder eine vergleichbare Bezugsgröße übertragen werden."@de .

:Adlig_geboren a owl:Class ;
    rdfs:label "Adlig geboren"@de ;
    :stringInRGX "de bar. gen."@la,
        "de com. gen."@la,
        "de ducum et comit. gen."@la,
        "de mil. gen."@la,
        "de nob. gen."@la,
        "ducis natus"@la,
        "nob. viri"@la ;
    rdfs:subClassOf :Sozialer_Stand ;
    skos:definition "Adlig geboren bezeichnet eine Person, die aufgrund ihrer Geburt dem Adel angehört, unabhängig von einer konkreten Adelstitelbezeichnung."@de ;
    skos:example "de bar. gen.:  RG 3/12: Arnoldus de Merode de bar. gen. m. prov. super can. et preb. eccl. s. Marie Rutten. Leod. dioc. ac abbatia b. Marie Namurcen. Leod. dioc. vac. per ob. Johannis Loniis, n. o. can. et preb. eccl. Leod. et s. Pauli Leod. necnon s. Castoris in Confluentia Trever. dioc. et b. Marie Aquen. Leod. dioc. ac decan. eccl. s. Ode Roden. Leod. dioc., cum disp. retin. dign. cum decan. ad 7 an. 14 nov. 1409 L 138 204."@la,
        "de com. gen.:  RG 4/41: Adolphus de Eppensteyn (Appensteyn, Eppesteyn) can. Colon. de com. gen. de conf. can. et preb. Magunt. vac. p. o. Cunonis de Herdam succoll., n. o. can. et preb. Colon. et Trever. c. archidiac. in Toleia ac s. Castoris in Confluentia necnon Monasterii Meynfelt Trever. dioc. 29 aug. 1426 S 201 18v."@la,
        "de ducum et comit. gen.: RG 8/1345: Georgius (de Baden ) de ducum et marchionum gen. motu pr. prov. de uno Meten. et al. Spiren. eccl. can. c. reserv. preb. 24. nov. 1458 V 498 242v-245r."@la,
        "de mil. gen.: RG 4/107: Albertus Braschuwitz (Braschiwitz) cler. Halberstad. de mil. gen.: de privil. curial. in absentia 9 mai. 1427 S 213 255r."@la,
        "de nob. gen.: RG 6/4: Abraham Johannis de lasothky can. Cracov. de nob. gen. de prepos. eccl. Lancicen . Gneznen. dioc. (80 m. a. p. ) vacat. p. res. Nicolai Lasothky necnon de disp. sup. def. et. (24 an. ) ac obtin. benef. incompat. unacum d. prepos. n. o. can. et preb. in eccl. Cracov. (20) 5. mart. 1448 S 424 150v."@la,
        "ducis natus: RG 3/5: Alexander nob. viri Semonithi ducis Masouie natus cler. Plocen., dilect. Oddonis diac. card. s. Georgii ad Velum Aureum m. prov. super prepos. Plocen. vac. per ob. Arnoldi Jacobi, n. o. gr. de can. sub expect. preb. eccl. Gneznen. et Wratislav., cum disp. super def. etat. 20 iul. 1409 L 138 54v."@la,
        "nob. viri: RG 3/5: Alexander nob. viri Semonithi ducis Masouie natus cler. Plocen., dilect. Oddonis diac. card. s. Georgii ad Velum Aureum m. prov. super prepos. Plocen. vac. per ob. Arnoldi Jacobi, n. o. gr. de can. sub expect. preb. eccl. Gneznen. et Wratislav., cum disp. super def. etat. 20 iul. 1409 L 138 54v."@la .

:Administrator a owl:Class ;
    rdfs:label "Administrator"@de ;
    :stringInRG "admin."@la ;
    :stringInRGX "administrator"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Administrator ist ein vom Apostolischen Stuhl bestellter Verwalter eines Bistums in Sonderfällen, insbesondere bei rechtlicher Behinderung des Bischofs an der Leitung der Diözese. Er besitzt, sofern die Ernennungsurkunde nichts anderes bestimmt, die Rechte eines vom Papst bestätigten Bischofselektus, hat wie ein Koadjutor Anspruch auf Unterhalt aus den Einkünften des Bistums und bleibt im Amt, bis die Behinderung endet oder ein neuer Bischof bestellt ist; gelegentlich bezeichnet Administrator auch einen Verwalter kirchlichen Vermögens. Vgl. Weigand, „Administrator“, in: LexMA 1, Sp. 155."@de ;
    skos:example "RG IV 00903: […] admin. eccl. Sedun. […]"@la,
        "RG VI 00093: [… ] ep. Constant. admin. Cur. […]"@la .

:Aebtissin a owl:Class ;
    rdfs:label "Äbtissin"@de ;
    :stringInRG "abba."@la,
        "abbam."@la,
        "abbat."@la ;
    :stringInRGX "abbatissa"@la ;
    rdfs:subClassOf :Klosteramt_Leitung ;
    skos:definition "Eine Äbtissin ist die Vorsteherin einer klösterlichen oder klosterähnlichen Gemeinschaft, insbesondere eines Frauenklosters."@de ;
    skos:editorialNote "Im RG steht abbat. meist für Abtei, kann aber auch die Äbtissin oder ihr Amt bezeichnen."@de ;
    skos:example "RG IV 00062: Agnes abba. mon. s. Stephani o. s. Aug. August. liberatur a visit. liminum 16 iun. l9 DC 5 97v."@la .

:Aenderung_des_Kollators a owl:Class ;
    rdfs:label "Änderung des Kollators"@de,
        "mutatio collatoris"@la ;
    :stringInRG "mutatio ad coll."@la ;
    :stringInRGX "mutatio coll."@la,
        "mutatio collationis"@la ;
    rdfs:subClassOf :Nachbesserung ;
    skos:definition "Eine mutatio collatoris ist die nachträgliche Änderung des Kollators, auf dessen Pfründen sich eine bereits gewährte Expektanz bezieht. Sie betrifft die Änderung einer grundsätzlich fortbestehenden Expektanz und kann deshalb im Regest auch mit perinde valere formuliert sein. Vgl. Bearbeitungshinweise, S. 56."@de ;
    skos:example "RG IX 00955: […] motu pr. de mutatione collationis ad can. et preb. eccl. b. Marie ad Gradus Colon. loco can. et preb. d. eccl. s. Florini […]"@la .

:Aenderung_einer_Expektanz a owl:Class ;
    rdfs:label "Änderung einer Expektanz"@de ;
    :stringInRGX "de mutatione gr. expect."@la ;
    rdfs:subClassOf :Nachbesserung ;
    skos:definition "Eine Änderung einer Expektanz ist die nachträgliche Änderung einer bereits gewährten Expektanz, insbesondere hinsichtlich der Pfründen, auf die sie sich bezieht."@de ;
    skos:example "RG IV 02492: Euerhardus Rode de mutatione gr. expect. videlicet de can. sub expect. preb. eccl. s. Johannis Osnaburg. et s. Martini Monast., n. o. prov. de benef. Prag. 18 apr. 1429 S 241 201v."@la .

:Akademische_Insignien a owl:Class ;
    rdfs:label "Akademische Insignien"@de ;
    :stringInRGX "doctoratus insignia"@la ;
    rdfs:subClassOf :Insignien ;
    skos:definition "Akademische Insignien sind legitimierende Kennzeichen einer verliehenen Würde, eines Amtes oder eines besonderen Ranges im universitären Kontext."@de ;
    skos:example "RG IX 01551: Georgius Teyninger prof. o. fr. herem. s. Aug. conv. sive dom. Monachen. Frising. dioc., art. doct., in theol. lector de conc. ut etiam extra septa domorum d. ord. morando usque ad 7 an. ius can. audire et legere ac in illo etiam doctoratus insignia recip. valeat &nbsp; 24. mai. 1466 S 595 203r."@la .

:Akolyth a :Niedere_Weihegrade,
        owl:NamedIndividual ;
    rdfs:label "Akolyth"@de ;
    :stringInRG "acol."@la ;
    :stringInRGX "acolitus"@la ;
    skos:definition "Ein Akolyth ist ein Kleriker mit Akolythat, der in der westlichen Liturgie zu allgemeinen Diensten und insbesondere zur Mithilfe bei Eucharistiefeier, Kommunionspendung und Eucharistieverehrung bestellt ist. Vgl. Kleinheyer, „Akolyth“, in: LThK 1, Sp. 293."@de ;
    skos:editorialNote "Kombinationen aus Kleriker- oder Weihegradangabe und Diözese, z. B. cler. Colon. dioc., acol. Colon. dioc., subdiac. Colon. dioc., diac. Colon. dioc. oder presb. Colon. dioc., bezeichnen im RG-Kontext die Inkardination, also die Diözese, in der der Kleriker den genannten Grad empfangen hat; sie bezeichnen nicht notwendig seinen aktuellen Aufenthalts-, Amts- oder Wirkungsort."@de ;
    skos:example "RG IV 00117: Albertus Klinger acol. Constant. de alt. ss. Martini et Leonardi in hosp. par. eccl. s. Michaelis in Hallis Herbip. dioc. vac. p. o. Conradi Hourlacher [.] 18 S 113 296v."@la .

:Altar_Institution a owl:Class ;
    rdfs:label "Altar Institution"@de ;
    :stringInRG "alt."@la ;
    :stringInRGX "altare"@la ;
    rdfs:subClassOf :Kirchliche_Institution ;
    skos:definition "Altar im institutionellen Sinn bezeichnet eine rechtlich und wirtschaftlich ausgestattete kirchliche Stiftung an einem bestimmten Altar, mit der in der Regel liturgische Pflichten, Einkünfte und eine Amtsträgerschaft verbunden sind."@de ;
    skos:example "RG IV 00013: Adam Fleszer primissarius in Kuinspach Spiren. dioc. cler. Spiren.: de conf. perp. primissarie ad alt. s. Katherine v. in par. eccl. ville Kongispach Spiren. dioc. vac. p. res. Petri Kuck, n. o. def. nat. ( c. s. ) disp. 20 mart. 1426 S 198 118r."@la .

:Altarist a owl:Class ;
    rdfs:label "Altarist"@de ;
    :stringInRG "rect. alt."@la ;
    :stringInRGX "altarista"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Altarist ist der Inhaber einer Altarpfründe, die keine Vikariatspfründe ist. Er ist von bloßen Hilfsgeistlichen ohne entsprechende Pfründeninhabung zu unterscheiden."@de ;
    skos:example "Johannes de [.] cler. Wormat. conf. can. et preb. eccl. s. Andree Wormat. vac. p. o. G. de [. . .] acc. auct. gr. F 207v. J. de Kuwilre rect. alt. in par. eccl. in Hambach Spiren. dioc.: f. gr. de benef. in eccl. Spiren. F 188."@la,
        "RG IV 00825: Bartholmeus Burgower […] cler. Constant. altarista alt. gloriose virg. Marie apud s. sepulcrum eccl. Constant. […]"@la .

:Amtsausuebung a owl:Class ;
    rdfs:label "Amtsausübung"@de ;
    :stringInRG "exercendi off."@la,
        "off. exercendi"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Die Klasse Amtsausübung bezeichnet die  Ausübung der mit einem bestimmten Amt verbundenen Aufgaben und Befugnisse."@de ;
    skos:example "RG I 02931: […] lic. exercendi off. vicariatus in archidiaconat. Meten. pro mag. Johanne de Varennis […]"@la .

:Amtsernennung a owl:Class ;
    rdfs:label "Amtsernennung"@de ;
    :stringInRGX "fit abb."@la,
        "fit acol. pape"@la,
        "fit subdiac. pape"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Amtsernennung ist die Ernennung einer Person zu einem bestimmten Amt. Im RG wird sie insbesondere durch Formulierungen wie fit („wird“) mit nachfolgender Amtsbezeichnung angezeigt."@de ;
    skos:example "Bischof: RG IV 06276: Johannes Albrici de Newesch preb. eccl. s. Petri Cruschuicien. Wladislav. dioc. fit ep. Ploc. 26 iun. 1421 C 118."@la,
        "Kurialer Notar: RG III 00444: Conradus senior Conradi ducis Slesie natus ex utroque parente de stirpe regali, prep. eccl. Wratislav. fit not. ap. sed. 9 sept. 1411 V 343 97v, (L 145 49v)."@la .

:Anhaenger a owl:Class ;
    rdfs:label "Anhänger"@de ;
    :stringInRG "adher."@la ;
    :stringInRGX "adherens"@la ;
    rdfs:subClassOf :Personenzuschreibung ;
    skos:definition "Ein Anhänger ist eine Person, die einer anderen Person, insbesondere einem Gegenpapst, oder einem Konzil zugerechnet wird."@de ;
    skos:editorialNote "Bei Anhängern eines Gegenpapstes wird nicht der gewählte Papstname, sondern der Geburtsname des Gegenpapstes angesetzt."@de ;
    skos:example "RG II 00025: Bertrandus olim. abb. mon. s. Antonii Vienn. o. s. Aug. Roberto adher. m. exig. a. d. abb. pecunias ante adhesionem collectas 2 aug. 1388 V 311 265v."@la .

:Annatenregister_I a owl:Class ;
    rdfs:label "Annatenregister (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "A"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Annatae"@la,
        "Archivio Segreto Vaticano, Camera Apostolica, Annatae"@la,
        "Libri obligationum annatarum"@la ;
    skos:definition """Annatenregister bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist.

Es ist Teil des kurialen Finanzarchivs. Für alle Pfründen, deren jährliches Einkommen 24 Gulden überstiegt, mussten Annaten (die Hälfte des Einkommens des ersten Jahres) an die Kurie entrichtet werden. Zu dieser Zahlung mussten sich die Kleriker gegenüber der Kammer verpflichten (obligieren). Diese Obligationen wurden hier schriftlich festgehalten. Die Einträge sind formalisiert, kurz und klar gegliedert. (Hermann Diener 1971 S. 348)"""@de .

:Annatenzahlung a owl:Class ;
    rdfs:label "Annatenzahlung"@de ;
    :stringInRG "ann."@la ;
    :stringInRGX "annata"@la ;
    rdfs:subClassOf :Zahlung_fuer_den_Erhalt_einer_Pfruende ;
    skos:definition "Eine Annatenzahlung ist eine an die päpstliche Kurie zu leistende Abgabe für ein vom Papst verliehenes oder zu besetzendes Benefizium, die nach dem Jahresertrag der Pfründe berechnet wird. Vgl. Bäumer, „Annaten“, in: LexMA 1, Sp. 662."@de ;
    skos:editorialNote """- annat tritt im RG auf als: annat.; annata; annate; annatam; annatarum; annatis; annatas
- Achtung: ann. kann auch für annuus - jährlich - stehen
- Annaten treten auch im Kontext von Obligationen auf: obligatio super annatis (o.s.a; oblig. sup. ann.; oblig. sup. annat.). Diese Fälle nicht als wirklich gezahlte Annatenzahlungen aufgefasst werden können - es sei denn, es gibt im Register zusätzlich einen dahingehenden Vermerk."""@de ;
    skos:example "Johannes Kiemberger licent. in decr.: solv. pro compositione annat. par. eccl. in Altzeim Ratisbon. dioc. 23 fl. p. manus Sigismundi Grim cler. Frising. dioc. 27.oct.74 FC I 1132 22r"@la .

:Annexkapelle_einer_Pfarrkirche a owl:Class ;
    rdfs:label "Annexkapelle einer Pfarrkirche"@de ;
    :stringInRGX "in capella corp. Christi annexa par. eccl. b. Marie Premslauien. Camin. dioc."@la ;
    rdfs:subClassOf :Kapelle ;
    skos:definition "Eine Kapelle, die sich in einer Pfarrkirche befindet."@de ;
    skos:example "RG IV 01603: Conradus Baldewini (Balduini) de archidiac. Usnamen. in eccl. Camin. ac de can. sub expect. preb. d. eccl. vac. p. n. prom. Sanderi de Bonow, n. o. vicar. eccl. s. Nicolai, in eccl. b. Marie Gripenwalden., in capella corp. Christi annexa par. eccl. b. Marie Premslauien. Camin. dioc. 30 oct. 1418 S 116 220r, L 197 109v."@la .

:Antoniter a owl:Class ;
    rdfs:label "Antoniter"@de ;
    :stringInRG "o. s. Ant."@la,
        "o. s. Antonii"@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Antoniter sind ein religiöser Orden. \"Um 1096 entstand in Südfrankreich aus einem Hospiz zur Versorgung von Pilgern und Kranken eine Bruderschaft, die sich der Krankenpflege widmete. 1247 entwickelte sich hieraus eine Ordensgemeinschaft, die mit Erlaubnis von Papst Innozenz IV. einen Konvent bildete, der nach der Augustinusregel lebte. Die Aufgabe des Ordens, der zahlreiche Spitäler betreute, war vor allem die Pflege und Behandlung am Antoniusfeuer (Mutterkornbrand) Erkrankter. Der Orden verbreitete sich in ganz Europa (rund 300 Häuser), bis es im späten Mittelalter durch Verweltlichung und Verpfründung zum Niedergang des Ordens kam. 1774 wurden die verbliebenen Häuser (rund 30) mit den Johannitern auf Malta vereinigt.\" (https://database.factgrid.de/wiki/Item:Q498921)"@de .

:Anwaltsauftrag a owl:Class ;
    rdfs:label "Anwaltsauftrag"@de ;
    :stringInRG "de advoc."@la ;
    rdfs:subClassOf :Beauftragung ;
    skos:definition "Auftrag, eine Verteidigung vor Gericht zu übernehmen."@de ;
    skos:example "RG VIII 00135: […] de advoc. et commiss. cause […]"@la,
        "RG VIII 00262: […] de advoc. et committ. causam in cur. tractam contra quosdam ambitiosos sup. capellis d. par. eccl. […]"@la .

:Arch_Vat_Arm_XXXIII_vol_12_I a owl:Class ;
    rdfs:label "Arch. Vat. Arm.  XXXIII vol. 12 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string ;
    :stringInRG "C"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:definition """Arch. Vat. Arm.  XXXIII vol. 12 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Bei diesem Band handelt es sich um ein Finanzregister der päpstlichen Kammer aus dem 14. Jahrhundert. (RG II S. 21)"""@de .

:Arch_Vat_Arm_XXXI_vol_36_I a owl:Class ;
    rdfs:label "Arch. Vat. Arm. XXXI vol. 36 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string ;
    :stringInRG "K"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:definition """Arch. Vat. Arm. XXXI vol. 36 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band ist ein Register für Ehrenkapläne (capellani honoris), einen päpstlichen Ehrentitel, der Klerikern besonderen Status verlieh. (RG II S. 21)"""@de .

:Arch_capit_di_S_Pietro_in_Vaticano_C_116_I a owl:Class ;
    rdfs:label "Arch. capit. di S. Pietro in Vaticano C 116 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string ;
    :stringInRG "P"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:definition """Arch. capit. di S. Pietro in Vaticano C 116 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in den Einträgen des Repertorium Germanicum erschlossen ist. 

Der Band beinhaltet hauptsächlich Urkunden aus dem Pontifikat Bonifaz' IX. (RG II S. 17)"""@de .

:Archidiakon a owl:Class ;
    rdfs:label "Archidiakon"@de ;
    :stringInRG "archidiac."@la,
        "archidiacon."@la,
        "archidiaconn."@la ;
    :stringInRGX "archidiaconalis"@la,
        "archidiaconatus"@la,
        "archidiaconus"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Archidiakon ist ein hoher kirchlicher Amtsträger, der ursprünglich als erster des Diakonskollegiums dem Bischof bei der Leitung des Bistums beigeordnet war und insbesondere Aufgaben in Vermögensverwaltung, Klerusaufsicht und Visitation wahrnahm. Seit dem 9. Jahrhundert entwickelte sich der Archidiakonat zu einem eigenständigen Amts- und Zuständigkeitsbereich innerhalb des Bistums, in dem Archidiakone je nach partikularen Statuten und Gewohnheiten unter anderem Investitionsrechte, Seelsorgeübertragung, Vermögensverwaltung sowie disziplinäre, freiwillige und Send-Gerichtsbarkeit ausüben konnten; vor dem Höhepunkt dieser Entwicklung im 13. Jahrhundert begannen Bischöfe, Konzilien und Synoden, diese Zuständigkeiten einzuschränken, die später insbesondere durch Offiziale in der Rechtsprechung und Generalvikare in der Bistumsverwaltung zurückgedrängt wurden. Vgl. Panzram, „Archidiakon“, in: LexMA 1, Sp. 896–897."@de ;
    skos:editorialNote "Ob eine Abkürzung die Verwaltungseinheit Archidiakonat oder das Amt des Archidiakons bezeichnet, muss kontextabhängig entschieden werden. Die Abkürzung archid. steht nur für das Amt des Archidiakons."@de ;
    skos:example "RG V 00120: […] ( exec.: ep. Culm., archidiac. eccl. Poznan. et cust. eccl. Wladislav.) […]"@la .

:Archivium_Arcis_I a owl:Class ;
    rdfs:label "Archivium Arcis  (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string ;
    :stringInRG "A. A."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio segreto Vaticano, Archivium Arcis"^^xsd:string ;
    skos:definition """Archivium Arcis bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist.

Ein Band stellt z. B. den frühen Ansatz einer Empfängerregistratur an der Kurie dar und wurde mit größeren Unterbrechungen bis 1539 fortgeführt. Weitere Bände enthalten Abschriften von Bullen, Briefen, Privilegien, Verträgen etc.. (RG VIII S. XX)"""@de .

:Arm_XXXIV_vol_4_I a owl:Class ;
    rdfs:label "Arm. XXXIV vol. 4. (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string ;
    :stringInRG "M"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Arch. Vat. Arm. XXXIV vol. 4"^^xsd:string ;
    skos:definition """Arm. XXXIV vol. 4. bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band wurde während der eiligen Flucht aus Rom im Jahr 1413 ursprünglich als vorläufiges Register angelegt, jedoch aufgrund der verzögerten Rückkehr nach Rom weitergeführt. Es ist als eine Art Notizbuch der päpstlichen Verwaltung zu erachten. (RG III S. 10)"""@de ;
    skos:editorialNote "Im RG III steht bei den Sigla: \"M (1) = Arch. Vat. Arm. XXXIV vol. 4\" allerdings kommt nur das \"M\" als Fundstellenangabe im RG III vor. Daher wurde \"(1)\" hier ignoriert."@de .

:Armarien_I a owl:Class ;
    rdfs:label "Armarien (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "Arm."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Armadi"@la ;
    skos:definition """Armarien bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Inhalt ist nicht organisch gewachsen, sondern wurde mehr zufällig zusammengefügt. Er enthält vorwiegend Abschriften von Lateranregisterbänden, Quittungen usw.. (Fink 1943 S. 27)"""@de .

:Arzt a owl:Class ;
    rdfs:label "Arzt"@de ;
    :stringInRGX "cirurgicus"@la,
        "medicus"@la,
        "phisicus"@la ;
    rdfs:subClassOf :Beruf ;
    skos:definition "Ein Arzt ist eine Person mit medizinischer Ausbildung, die berufsmäßig Kranke untersucht, diagnostiziert und behandelt. Vgl. G. Baader, \"Arzt\", in: LexMA  1, Sp. 1098-1101."@de ;
    skos:editorialNote """Vgl. Manfred Stürzbecher: The physici in German-speaking countries from the Middle-Ages to the Enlightenment. In: A. Russell (Hrsg.): The Town and the State Physician in Europe from the Middle Ages to the Enlightenment. Wolfenbüttel 1981, S. 123–129.

Die Abkürzung med. findet sich nur für das Fach medicina, nicht für medicus."""@de ;
    skos:example "RG IX 00097: Albertus de Opatovo med. doct. et theol. bac. , phisicus regis Polonie de disp. ad 2 incompat. benef., Et de 2 par. eccl. ad 5 an. 16. apr. 1466 S 593 178rs."@la,
        "RG V 01106: Conradus Everardi med. doct. et medicus Barbare Romanorum imperatricis et Hungarie ac Bohemie etc. regine de can. et preb. eccl. Alberegalien. Vesprimien. dioc. (12 m. arg. ) vac. p. ingr. mon. s. Martini de Neapuli o. Cartus. Ladislai Choff; n.o. canonn. et prebb. eccl. Agrien., eccl. Ratisbon. ac Wratislav. dioc. (!) (insimul 12 m. arg. ) [MHI II 350, p. 126] 9. oct. 1434 S 299 96v."@la,
        "RG VIII 05440: Theobaldus Werner cirurgicus Basil. qui exnunc in fam. pape recip. litt. passus, gratis 9. iun. 1459 V 499 369v."@la .

:Auditor a owl:Class ;
    rdfs:label "Auditor"@de ;
    :stringInRG "aud."@la,
        "aud. gen."@la,
        "aud. litt. contradictarum"@la ;
    :stringInRGX "aud. curie camere gener."@la,
        "aud. generalis causarum curie"@la,
        "auditor"@la,
        "causarum curie camere gener. aud."@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Auditor ist ein beauftragter Amtsträger, der Rechtsstreitigkeiten zur Entscheidung vorbereitet, indem er Beteiligte anhört und Beweise erhebt. Sein Auftrag kann einen Einzelfall oder eine allgemein umschriebene Vielzahl von Prozessen betreffen; je nach Auftrag legt er die Akten dem Auftraggeber zur Entscheidung vor oder fällt als delegierter Richter selbst das Urteil. Der Ausdruck setzte sich im kirchlichen Bereich im 13. Jahrhundert als terminus technicus durch; an der Kurie waren besonders die Auditoren der Audientia sacri palatii (Rota), der Audientia litterarum contradictarum, der Audientia Camerae apostolicae und der Kardinäle wichtig. Vgl. G. Dolezalek, „Auditor“, in: LexMA 1, Sp. 1195–1196."@de ;
    skos:example "RG III 00043: Fredericus Deyst decr. doct fit aud. 12 febr. 1410 M 16."@la .

:Aufgabe_der_Seelsorge a owl:Class ;
    rdfs:label "Aufgabe der Seelsorge"@de ;
    :stringInRG "dim. quoad cur."@la ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Die Aufgabe der Seelsorge ist ein Ereignis, bei dem ein Pfründeninhaber angibt, ein Benefiz weiterhin zu besitzen, die damit verbundene Seelsorge jedoch abgegeben zu haben."@de ;
    skos:editorialNote "Die Abkürzung \"dim. quoad cur.\" kommt so nur in RG 2 vor."@de ;
    skos:example "RG II 00255: Adam Manhart de superiori Heymbach cler. Magunt. f. gr. de benef. ad. coll. abbe. etc. mon. in Nunnenmonster Wormat. o. Cist., n. o. benef. ad coll. abb. etc. mon. Montissanctidysibodi o. Cist. d. dioc. dim. quoad cur., 14 nov. 1394 L 37 145."@la .

:Aufhebung_einer_Strafe_abolitio a owl:Class ;
    rdfs:label "Aufhebung einer Strafe (abolitio)"@de ;
    :stringInRG "abol."@la ;
    :stringInRGX "abolitio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Aufhebung einer Strafe ist die Beseitigung einer bestehenden kirchenrechtlichen Strafe, eines rechtlichen Makels oder einer damit verbundenen Rechtsfolge."@de ;
    skos:editorialNote "Im RG kann die Aufhebung einer Strafe auf unterschiedliche Bezugsobjekte gerichtet sein, insbesondere auf Zensurstrafe, Irregularität, Inhabilität, Infamie, Suspendierung, Gewaltdelikte oder einen Rechtsstreit (lis). Der Grund des rechtlichen Makels oder der Strafe wird oft unmittelbar anschließend genannt, besonders in einem quia-Satz."@de ;
    skos:example "RG III 01782: […] fac. abol. inhabil. cler., qui guerris interfuerint […]"@la,
        "RG IX 00579: […] et de abol. […]"@la .

:Aufschub a owl:Class ;
    rdfs:label "Aufschub"@de ;
    :stringInRG "prorog."@la ;
    :stringInRGX "moratorium"@la,
        "prorogatio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Ein Aufschub ist die Gewährung einer zeitlichen Verlängerung oder Stundung für die Erfüllung einer rechtlichen, finanziellen oder administrativen Verpflichtung. Im RG bezeichnet moratorium den Zahlungsaufschub gegenüber Gläubigern; die zeitliche Begrenzung wird im Regest angegeben. Vgl. Bearbeitungshinweise, S. 67. Prorogatio bezeichnet eine Fristverlängerung, insbesondere für die Ausstellung päpstlicher Briefe, Zahlungstermine oder Weiheempfangstermine. Vgl. Bearbeitungshinweise, S. 55."@de ;
    skos:editorialNote "Bezieht sich auf andere Ereignisse, z. B. Geldzahlung oder Dispens."@de ;
    skos:example "RG I 01666: […] prorog. termini ad div. beneficia obtinenda in civ. et dioc. Trever. […]"@la,
        "RG V 08335: Simon (de Chayrexi) abb. mon. s. Arnulphi e.m. Meten. o. s. Ben. conc. ei moratorium 5 mensium sup. commun. serv. debito […]"@la,
        "RG VII 02195: Nicolaus [Crebs] (de Cusa) tit. s. Petri ad vincula presb. card., ep. Brixin. moratorium contra Sigismundum Austrie ducem c. citatione ad audientiam ap. 12 nov. 1457 gratis V 461 171r-172v."@la .

:Augustinereremiten a owl:Class ;
    rdfs:label "Augustinereremiten"@de ;
    :stringInRG "o. fr. herem. s. Aug."@la,
        "o. s. Aug."@la ;
    rdfs:subClassOf :Orden ;
    skos:altLabel "Augustiner"@de ;
    skos:definition "Die Augustinereremiten sind ein religiöser Orden. \"Die Augustinereremiten entstanden Mitte des 13. Jahrhunderts durch den Zusammenschluss mehrerer Eremitenverbände, die sich der Augustinusregel verpflichtet hatten. Die Gründung erfolgte 1244 unter Innozenz IV., 1256 wurde der Vereinigungsprozess mit der päpstlichen Bulle 'Licet ecclesiae' durch Alexander IV. abgeschlossen. Der Orden verbreitete sich rasch im gesamten christlichen Abendland. Die Augustinereremiten werden zu den Bettelorden gezählt. Entsprechend der Augustinusregel versteht sich der Orden als eine apostolische Bruderschaft, deren Ideal die Güter- und Liebesgemeinschaft im Geist evangelischer Armut ist. Sie kümmern sich vor allem um Predigt und Volksseelsorge, seit dem 17. Jahrhundert auch um die Bildung der Jugend (Gymnasien und Internate). Die größte Verbreitung erreichte der Orden Mitte des 18. Jahrhunderts.\" (https://database.factgrid.de/wiki/Item:Q143826)"@de .

:Augustinus_de_Nisa a :Person,
        owl:NamedIndividual ;
    rdfs:label "Augustinus de Nisa"@de ;
    :hat_studiert_an :Universitaet_Prag .

:Ausserkraftsetzung a owl:Class ;
    rdfs:label "Außerkraftsetzung"@de ;
    :stringInRG "derog."@la ;
    :stringInRGX "derogatio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Außerkraftsetzung (Derogation) ist die Aufhebung oder Suspendierung der Geltung entgegenstehender rechtlicher Bestimmungen für einen konkreten Rechtsakt. Bei einer Provision können solche entgegenstehenden Bestimmungen außer Kraft gesetzt werden. Vgl. Bearbeitungshinweise, S. 66."@de ;
    skos:editorialNote """Bezieht sich auf andere Gnaden:
- Pfründenvorrecht

Bezieht sich auf Objekte:
- Statut 
- Patronatsrecht"""@de ;
    skos:example "Antonius Vliers cler. Leod. dioc. Marini aep. Tarentin. fam. de exped. litt. sup. d. vicar. vac. p. o. Cornelii Geymmers c. derog. iuris patron. et s. d. prime supplic. S 502 244v."@la,
        "RG VI 01630: Godefridus de Waya cubicularius et fam. pape de nob. gen. derogatio statutorum eccl. b. Marie Traiect., quod dec. presens debeat esse 3. oct. 1452 V 422 171v-173v."@la .

:Avignonesische_Register_I a owl:Class ;
    rdfs:label "Avignonesische Register (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG I"^^xsd:string ;
    :stringInRG "A"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Registra Avinionensia"@la ;
    skos:definition """Avignonesische Register bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Es ist zur Zeit des großen Schismas entstanden und beinhaltet hauptsächlich Kanzlei- und Bullenregister (Gratial- und Justizsachen d.h. Benefizialangelegenheiten, Dispensen und Ablässe), diese handschriftlichen Archivinventare werden von maschinenschriftlichen Indice ergänzt. Die Reihe endet im 15. Jahrhundert und wird dann vollständig vom Lateranregister ersetzt. Es ist in Pontifikate eingeteilt und besitzt innerhalb eine durchlaufende Bandzählung. (Hermann Diener 1971 S. 319)"""@de ;
    skos:editorialNote "Nur in Band I steht \"A\" für die Avignonesischen Register. In allen anderen Bänden steht \"A\" für die Annatenregister."@de .

:Bakkalaureat a owl:Class ;
    rdfs:label "Bakkalaureat"@de ;
    :stringInRG "bac."@la ;
    :stringInRGX "baccalarius"@la,
        "baccalauriatus"@la ;
    rdfs:subClassOf :Akademischer_Grad ;
    skos:definition "Das Bakkalaureat ist ein universitärer Grad, der nach einem nach Fakultät unterschiedlich langen Studium sowie bestandenen Vorprüfungen und Disputationsleistungen verliehen wurde und zur selbständigen, meist kursorischen Lektüre bestimmter Texte, zur aktiven Teilnahme an Disputationen und gegebenenfalls zur Kandidatur für das Lizentiat berechtigte. Vgl. J. Verger, „Baccalarius“, in: LexMA 1, Sp. 1323."@de ;
    skos:example "Bakkalaureat in Geisteswissenschaften: bac. ... in art. (RG 2/715)"@la,
        "Bakkalaureat in Medizin: bac. in med. (RG 2/715)"@la,
        "Bakkalaureat in Theologie: bac. in theol. (RG 2/2543)"@la,
        "Bakkalaureat in beiden Rechten: bac. in utr. iur. (RG 5/45)"@la,
        """Bakkalaureat in kanonischem Recht: bac. in decr. (RG 2/51);
bac. in iur. can. (RG 2/585)"""@la,
        "Bakkalaureat in weltlichem Recht: bac. in leg. (RG 4/755)"@la .

:Barbier a owl:Class ;
    rdfs:label "Barbier"@de ;
    :stringInRGX "barbitonsor"@la ;
    rdfs:subClassOf :Beruf ;
    skos:definition "Ein Barbier ist ein handwerklich-medizinischer Beruf, der im Mittelalter Tätigkeiten der Haar- und Bartpflege mit einfachen medizinischen und chirurgischen Aufgaben verband. Zu seinen Aufgaben gehörte insbesondere der Aderlass. Vgl. LexMA 1, Sp. 1444."@de ;
    skos:example "RG IV 00017: Adam de Juliaco laicus Colon. salv. cond. (interfuit homicidio p. Nicolaum de Spira barbitonsorem in personam Johannis de Parka commisso et vulneratus exstitit tamquam sedator) 20 nov. 1430 DC 13 130v."@la .

:Baron_Amt a owl:Class ;
    rdfs:label "Baron Amt"@de ;
    :stringInRG "bar."@la ;
    :stringInRGX "baro"@la ;
    rdfs:subClassOf :Herrschaftstraeger ;
    skos:definition "Ein Baron ist ein Angehöriger der Aristokratie, der im Hochmittelalter als sozial herausgehobener Lehnsträger in enger lehnsrechtlicher Beziehung zu einem Fürsten stehen und besondere Jurisdiktionsgewalt besitzen konnte; seit dem Spätmittelalter bezeichnet der Begriff zunehmend einen abgegrenzten feudalen Rang und seit dem 16. Jahrhundert im deutschen Raum einen Adelstitel, der dem Freiherrn entspricht. Vgl. U. Mattejiet, „Baron (baro)“, in: LexMA 1, Sp. 1476–1477."@de ;
    skos:editorialNote "Wenn kein Herrschaftsgebiet zum Titel genannt wird, wird „Baron“ als Angabe zum sozialen Stand gefasst; wenn ein Herrschaftsgebiet genannt wird, als Weltliches Amt."@de ;
    skos:example "RG VI 00136: Alsso de Sterenberg baro et Matheus Slichk mil. burggravius in Egra et in Elenpogen Prag. dioc. et eorum ux. de alt. port. necnon de rem. plen. 5. apr. 1452 S 458 118r."@la .

:Baron_Stand a owl:Class ;
    rdfs:label "Baron Stand"@de ;
    rdfs:subClassOf :Sozialer_Stand .

:Baronat a owl:Class ;
    rdfs:label "Baronat"@de ;
    :stringInRG "baron."@la ;
    :stringInRGX "baronatus"@la ;
    rdfs:subClassOf :Ort ;
    skos:definition "Ein Baronat, auch Baronie, ist ein freies Lehen oder eine Besitzung, an die der Titel eines Barons oder Freiherren gebunden sein kann."@de ;
    skos:example "RG III 00333: Beydbur domus fr. ord. Herem. Colon. dioc.: m. incorp. par. eccl. in Beydburreyfercheyt Colon. dioc., super qua ius patron. Johannes bar. baron. de Reyferscheit Colon. dioc. fratribus d. donavit 2 dec. 1410 L 150 162."@la .

:Basilika a owl:Class ;
    rdfs:label "Basilika"@de ;
    :stringInRGX "basilica"@la ;
    rdfs:subClassOf :Kirche ;
    skos:definition "Eine Basilika ist eine Kirche mit besonderer kirchlicher Ehrenbezeichnung. Im RG bezeichnet der Begriff vor allem die Basilika St. Peter in Rom."@de ;
    skos:example "RG V 00128: Albertus Johannis (de Jarossowo) archidiac. Pczewen. (Pczeven., Pczowen., Pezevien.) in eccl. Poznan. recip. in min. penitentiarium in basilica b. Petri de Urbe et in R. cur. ac in cap. pape 6. oct. 1436 L 336 13vss."@la .

:Bautaetigkeit a owl:Class ;
    rdfs:label "Bautätigkeit"@de ;
    :stringInRG "erig."@la ;
    :stringInRGX "erectio"@la,
        "fundandi"@la,
        "fundatio"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition """"Hierunter fallen die Bitten um die Erlaubnis zur Errichtung einer neuen kirchlichen Institution oder der Erhebung einer Kaplanei/Vikarie zur Pfarrkirche bzw. Pfarrkirche zur Kollegiatkirche etc., deren Motive (Distanz, Naturbedingungen, Förderung des Seelenheils etc.) in der Regel nicht regestiert werden"
(Bearbeitungshinweise, S. 58)."""@de ;
    skos:example "RG IX 00123: […] de lic. erig. capel. […]"@la,
        "RG IX 00124: […] de lic. erig. 5 vel 6 alt. in par. eccl. […]"@la,
        "RG IX 00600: […] de lic. erig. al. scolas in paroch. s. Jacobi d. op. iuxta morem patrie […]"@la,
        "RG IX 00700: […] lic. fundandi plures domos in regno Polonie […]"@la .

:Begarden a owl:Class ;
    rdfs:label "Begarden"@de ;
    :stringInRGX "Begardorum"@la ;
    rdfs:subClassOf :Religioese_Laienvereinigung ;
    skos:definition "Begarden sind Angehörige semireligiöser Männergemeinschaften, die ohne Ordensgelübde ein gemeinschaftliches religiös geprägtes Leben führten und ihren Lebensunterhalt häufig durch Betteln oder handwerkliche Arbeit bestritten. Sie entstanden seit dem frühen 13. Jahrhundert vor allem in den Niederlanden, waren unter anderem in Krankenpflege und Totenbestattung tätig und konnten unter Häresieverdacht geraten. Vgl. FactGrid, Item Q640843."@de ;
    skos:example "RG III 01031: Jacobus prep. mon. in Walsse Constant. dioc. m. (Johanni dec. eccl. Trident. apud cur. commor. ) priv. de sua prepos., quia perversum modum celebrandi div. off. in presentia Begardorum vel Beginarum in eccl. dicti mon. permiserat 8 dec. 1414 L 176 267."@de .

:Beginen a owl:Class ;
    rdfs:label "Beginen"@de ;
    :stringInRGX "beginarum"@la ;
    rdfs:subClassOf :Religioese_Laienvereinigung ;
    skos:definition "Eine Begine ist eine Frau, die allein oder in Gemeinschaft ein religiös geprägtes Leben führte, ohne eindeutig dem Laienstand oder einem Orden zuzugehören. Beginen sind seit dem ausgehenden 12. Jahrhundert vor allem im Raum Brabant belegt, traten besonders im Spätmittelalter hervor, verdienten ihren Lebensunterhalt häufig durch handwerkliche Tätigkeiten wie Weben und konnten unter Häresieverdacht geraten. Vgl. FactGrid, Item Q640848."@de ;
    skos:example "RG V 06054: Johannes de Wormer mag., curatus beginarum in Herlem Traiect. dioc., suique consocii Johannes de Scoten presb. et Isebrandus de Crummeuyl (Crummenye) presb. ac famm. eorundem ceterique confessores beginarum p. civit. et provin. Colon. constit. ac eorum famm. de lic. elig. confess. et de mort. artic. 18. aug. 1434 S 297 281r."@la .

:Beichte_hoeren a owl:Class ;
    rdfs:label "Beichte hören"@de ;
    :stringInRGX "audiendi confessiones"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Die Beichte hören ist eine der Aufgaben von Pfarrern gegenüber ihren Pfarrgemeindemitgliedern; diese Fakultät kann gegebenenfalls auf weitere Personengruppen ausgeweitet werden."@de ;
    skos:example "RG IX 00460: […] et de lic. d. plebano audiendi confessiones tam de d. civit. quam de d. dioc. recurrentium […]"@la .

:Beichtvater a owl:Class ;
    rdfs:label "Beichtvater"@de,
        "confessor"@la ;
    :stringInRG "confess."@la ;
    :stringInRGX "confessorem"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Ein Beichtvater ist ein Priester, der die Beichte abnimmt und aufgrund des Pfarrzwangs für die Pfarrgemeindemitglieder zuständig ist; Lizenzen können jedoch die freie Wahl des Beichtvaters ermöglichen."@de ;
    skos:example "RG I 00029: Albertus ep. Tarbat. S 50 105 (petit div. indulta eligendi confessorem, providendi 2 personis de can. sub expect. preb. etc. privandi adher. Barth. beneficiis eaque aliis conferendi) […]"@la,
        "RG I 01534: […] lic. eligendi confessorem […]"@la,
        "RG II 01898: […] lic. elig. confess. […]"@la .

:Beide_Rechte a owl:Class ;
    rdfs:label "Beide Rechte"@de ;
    :stringInRG "utr. iur."@la,
        "utroque iure"@la ;
    rdfs:subClassOf :Recht ;
    skos:definition "„Beide Rechte“ bezeichnet die Verbindung von kanonischem und weltlichem Recht in Studium oder akademischem Grad."@de ;
    skos:example "RG V 00045: Adrianus de Hee (Hec) mag. in art. et script. in registro supplic. (de m. pape signatarum) bac. in utr. iur., mag. in art., cler. et script. in registro supplic.: de benef. Leod. dioc. vac. p. resign. Arnoldi Haeck (I) 27. oct. 1445 S 408 263rs."@la .

:Berater a owl:Class ;
    rdfs:label "Berater"@de ;
    :stringInRGX "consiliarius"@la ;
    rdfs:subClassOf :Herrschaftsnahe_Verwaltungs-_und_Hofaemter ;
    skos:altLabel "Rat"@de ;
    skos:definition "Ein Berater (consiliarius) ist ein weltlicher Amtsträger, der Beratungs- oder Mitwirkungsfunktionen in städtischen oder landesherrlichen Herrschafts- und Verwaltungszusammenhängen wahrnimmt. In hochmittelalterlichen Städten sind consiliarii seit dem Ende des 12. Jahrhunderts belegt und stehen den späteren consules nahe, sind aber von der Ratsverfassung zu unterscheiden; zugleich begegnet der Begriff auch im Bereich weltlicher Landesherrschaft. Vgl. Köbler, „Consiliarius civitatis“, in: LexMA 3, Sp. 160."@de ;
    skos:example "RG VI 00036: Adolphus Quade mil. consiliarius Gerardi ducis Juliacen. et Monten. et eius in patria de Angremont capitaneus et locumtenens gener. et Borghardus Stechke domic. Colon. dioc. de absol. excom. emisse p. concilium Basil. in lite sup. hereditate 5. sept. 48 S 430 143r, L 451 57rs, l.b. oct. 1448 T 6 267r."@la .

:Bestaetigung a owl:Class ;
    rdfs:label "Bestätigung"@de ;
    :stringInRG "approb."@la,
        "conf."@la ;
    :stringInRGX "approbatio"@la,
        "confirmatio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Bestätigung ist die erneute Anerkennung und Bekräftigung eines bereits früher von derselben oder einer anderen Person gewährten Privilegs oder Rechts. Der bestätigte Sachverhalt kann sachlich unterschiedlich gelagert sein; sein Kern wird im Regest wiedergegeben. Vgl. Bearbeitungshinweise, S. 58f."@de ;
    skos:editorialNote """Bezieht sich auf Objekte: 
- Kauf

Bezieht sich auf Gnaden:
- Exemption"""@de ;
    skos:example "RG VI 00056: Agnes de Bronchorst de nob. gen. et. 23 an. de approb. elect. in abba. sec. eccl. s. Viti Altinen. Traiect. dioc. (90 m. arg. ) vac. p. o. Lucie de Kerpen 18. iun. 47 S 418 62r, L 435 47rs, l.b. aug. 1447 T 6 190r."@la,
        """cassatio confirmationis: 

RG II 02500: […] cass. conf. exemtionis d. dom. Wilhelmo de Scoten coll. a iurisdictione dom. hosp. Traiect. a Bartholomeo Carrafa de Neapoli concesse […]"""@la .

:Besuchspflicht_Papst a owl:Class ;
    rdfs:label "Besuchspflicht Papst"@de ;
    :stringInRG "visit. liminum"@la ;
    :stringInRGX "visitandi limina appl."@la ;
    rdfs:subClassOf :Pfruendenpflicht ;
    skos:definition "Die Besuchspflicht beim Papst ist die Verpflichtung von Bischöfen und bestimmten Äbten, dem Papst regelmäßig persönlich in Rom (an den Apostelgräbern) Bericht zu erstatten; von dieser Pflicht konnte dispensiert werden. Vgl. RG Bearbeitungshinweise, S. 53."@la ;
    skos:example "Johannes abb. mon. s. Emmerami Ratisbon. o. s. Ben.: de absol. ab iuram. visitandi limina appl., Conc. ad 5 an."@la,
        "RG IV 00062: Agnes abba. mon. s. Stephani o. s. Aug. August. liberatur a visit. liminum […]"@la .

:Birgitten a owl:Class ;
    rdfs:label "Birgitten"@de ;
    :stringInRG "S. Salvatoris"@la,
        "o. s. Brigide"@la,
        "o. s. Brigitte"@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Birgitten sind ein religiöser Orden. \"Der Name des Ordens, der der Regel des Heiligen Augustinus folgt, geht auf die mittelalterliche Mystikerin Birgitta von Schweden († 1373) zurück. Nach dem Tod ihres Mannes widmete Birgitta ihr Leben dem Gebet und erlebte Visionen, von denen eine die Gründung eines Ordens war. 1370 gestattete Papst Urban V. die Stiftung eines Nonnen- und eines Priesterklosters in Vadstena mit der Regula Salvatoris als Satzung zur Augustinusregel. Weitere Klöster folgten, jedes mit nicht mehr als 60 Nonnen. Jedem Kloster war eine parallele Gemeinschaft von Mönchen angegliedert, die unter der Leitung der Äbtissin das gleiche liturgische Leben teilten. Der Orden, der Demut, Einfachheit und Kontemplation betonte, blühte bis zur Reformation und wurde 1595 aus Schweden verbannt. Nach dieser Zeit gab es keine Birgittinermönche mehr; nur vier selbständige Nonnenhäuser überlebten die Säkularisation: eines in England, ein weiteres in Bayern (Altomünster) und zwei in den Niederlanden.\" (https://database.factgrid.de/wiki/Item:Q1195147)"@de ;
    skos:example "RG V 08261: Sifridus Cantelborg (Cantelberg) cler. Pomezan. dioc. de capel. s. Antonii e.m. Tarbat. (4 m. arg. ) vac. p. ingr. mon. e.m. Reval. o. s. Brigitte p. Nicolaum Volczen presb. Havelberg. dioc. 5. apr. 1438 S 345 243v."@la .

:Bischoefliche_Insignien a owl:Class ;
    rdfs:label "Bischöfliche Insignien"@de ;
    :stringInRGX "insignia pontific."@la,
        "insigniis pont."@la,
        "insigniis pontificalibus"@la,
        "pont. insigniis"@la ;
    rdfs:subClassOf :Insignien ;
    skos:definition "Bischöfliche Insignien bezeichnen die Zeichen bischöflicher Würde, deren Verleihung auch ehrenhalber an Prälaten erfolgen kann."@de ;
    skos:example "RG V 06867: […] lic. utendi pont. insigniis et benedicendi in ipso mon. […]"@la .

:Bischoeflicher_Siegelbewahrer a owl:Class ;
    rdfs:label "Bischöflicher Siegelbewahrer"@de ;
    :stringInRGX "sigillifer curie Meten."@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein bischöflicher Siegelbewahrer ist ein Amtsträger oder Bediensteter eines Bischofs, dem die Verwahrung beziehungsweise der Gebrauch des bischöflichen Siegels anvertraut war."@de ;
    skos:example "Albertus Johannis presb. et sigillifer curie Meten. de can. et preb. eccl. Meten. […]"@la .

:Bischofselekt a owl:Class ;
    rdfs:label "Bischofselekt"@de,
        "episcopus electus"@la ;
    :stringInRG "el."@la ;
    rdfs:subClassOf :Bischof ;
    skos:definition "Ein Bischofselekt ist eine zum Bischof gewählte Person, die noch nicht offiziell bestätigt oder eingesetzt ist."@de ;
    skos:editorialNote "Wenn el. (electus) im Regest vor einer Diözese steht, bezeichnet es einen gewählten Bischof; die Formulierung in ep. el. ist nur selten ausdrücklich belegt."@de ;
    skos:example "Albertus [de Hoya] el. Minden. l.b. iun. 1448 T 6 247r."@la,
        "in ep. el.: RG V 01167: Conradus de Hohenrechberg(h) (Hohen Rechberg, Habenrechberg) de nob. et potentium gen., can. et prep. eccl. Cur., p. capit. d. eccl. in ep. el.: de nova prov. de omn. beneff. que adhuc obtin. et expectat, quia possessiones et iura d. eccl. occupate sint 6. aug. 1440 S 366 97rs."@la .

:Botschafter a owl:Class ;
    rdfs:label "Botschafter"@de ;
    :stringInRG "ambassiator"@la ;
    rdfs:subClassOf :Funktion ;
    skos:definition "Ein Botschafter ist eine mit einer politischen Mission betraute Person."@de ;
    skos:example "RG IV 01307: Busso de Vicedominis miles ambassiator Wilhelmi lantgravii Thuringie ac marchionis Misnen."@la .

:Buergergemeinschaft a owl:Class ;
    rdfs:label "Bürgergemeinschaft"@de ;
    :stringInRGX "Proconsules et consules et commune op."@la,
        "universitas ville"@la ;
    rdfs:subClassOf :Personengruppe ;
    skos:definition "Die Bürgergemeinschaft bezeichnet eine Personengruppe, die sich als einem Dorf oder einer Stadt zugehörig beschreibt."@de ;
    skos:example "\"Proconsules et consules et commune op.\": RG IX 01002: Daventria (Davantria) Proconsules et consules et commune op. D. Traiect. dioc. referentes quod d. op. adeo populosum exist. quod infra limites eccl. b. Marie ( p. secularem regi solite) quidem 8000 et infra lim. eccl. s. Nicolai ep. ( p. religiosum o. Prem. regi solite) 6000 parochiani existunt et quod ob nonnullas nundinas mercatores de diversis partibus confluunt: de indulto ut dd. eccl. p. presb. idoneos in theol. aut in altero iurium doct. vel saltem in eisdem theol. seu altero iurium lic. gubernari valeant 22. oct. 1467 S 616 16vs."@la,
        "\"universitas ville\": RG IV 00904: Bernang universitas ville Constant. dioc.: m. erigendi in par. eccl. capellam ss. Michaelis et Margarete quia par. eccl. in Stekboren d. dioc. cuius parrochiani sunt vix sine difficultate adire non possunt 15 mai. 1428 L 279 67r."@la .

:Buergermeister a owl:Class ;
    rdfs:label "Bürgermeister"@de ;
    :stringInRG "burgimag."@la ;
    :stringInRGX "burgimagister"@la,
        "magister civium"@la,
        "proconsul"@la ;
    rdfs:subClassOf :Kommunale_Aemter ;
    skos:definition "Ein Bürgermeister ist ein städtischer Amtsträger, der vielfach als Vorsitzender eines kollegialen Verwaltungsorgans und als Repräsentant der städtischen Gemeinschaft fungiert und je nach Ort und Zeit exekutive und judikative Aufgaben wahrnehmen kann. Der Begriff ist seit der Mitte des 13. Jahrhunderts belegt; lateinische Entsprechungen sind unter anderem magister civium, magister burgensium und burgimagister. Vgl. Köbler, „Bürgermeister“, in: LexMA 2, Sp. 1047–1048. Die Bezeichnung proconsul kann ebenfalls für Bürgermeister stehen. Vgl. Hergemöller (ed.) 2000, S. 19."@de ;
    skos:example "RG IV 00660: Arnoldus Jordens iun. (Jordentz) civis Magdeburg. et Metta uxor proconsul Magdeburg. et uxor: interd. 8 nov. 1425 L 256 287v."@la,
        "RG IV 14185: Ulma mag. civium etc. op. Constant. dioc.: magister civium etc.: de lic. celebrandi post expulsionem excom. 19 ian. 1424 S 174 46v."@la .

:Bullator a owl:Class ;
    rdfs:label "Bullator"@de ;
    :stringInRGX "bullator"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Bullator ist ein Mitarbeiter des päpstlichen Siegelamtes, der an der Besiegelung von Papsturkunden mitwirkte und die aus der Bullentaxe eingehenden Gelder verwaltete. Das Amt wurde gewöhnlich zwei lese- und schreibunkundigen Personen, meist Laienkonversen des Zisterzienserordens, übertragen (bullatores, fratri barbati), damit an den Urkunden im Siegelamt nichts mehr geändert oder verfälscht werden konnte; für die spätere schriftliche Rechnungsführung zogen die Bullatoren clerici litterati familiares heran. Vgl. RG 3, S. 21*."@de .

:Bulle a owl:Class ;
    rdfs:label "Bulle"@de ;
    :stringInRGX "bulla"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"Seit dem 13. Jh. wird die Bezeichnung B. vom Siegel auf die ganze Urkunde übertragen, und zwar zunächst nur auf eine bestimmte Urkundenart, später (etwa seit dem 15. Jh.) auf alle Urkunden mit Bleisiegel; für das Siegel selbst kommt dann die Bezeichnung »plumbum« auf. Der amtl. Sprachgebrauch und die moderne wissenschaftl. Terminologie halten aber an der engen Bedeutung fest. Diese B.n im engeren Sinne stehen auf der Mitte zw. den →Privilegien, die feierlicher, und den →Litterae, die minder aufwendig als sie ausgestattet sind. […]\" (Th. Frenz, \"Bulle\", in: LexMA 2, Sp. 934-935)"@de ;
    skos:example "RG VII 01306: Johannes Bodeker (de Castronovo) perp. vic. in eccl. b. Marie Hamburg. Bremen. dioc. Georgii de Flisco ep. card. fam. bulla sup. par. eccl. in Werlte habetur Leonardo de Vernaciis merc. Florentin. in cur. 24 mart. 1456 OP 3 9r."@la .

:Burg a owl:Class ;
    rdfs:label "Burg"@de ;
    :stringInRGX "castrum"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Ein Bauwerk, das militärischen, administrativen und herrschaftlichen Zwecken dient."@de ;
    skos:example "RG VIII 00125: Aldenburg Prep. etc. eccl. s. Georgii in castro A. Nuemburg. dioc. et Fridericus dux Saxonie : de incorp. capel. s. c. in Craschiritzleide et Michaer que de iur. patron. d. ducis exist. (simul 8 m. arg. ) mense capitulari 28. ian. 1464 S 571 242r."@la .

:Burg-_oder_Schlosskapelle a owl:Class ;
    rdfs:label "Burg- oder Schlosskapelle"@de ;
    :stringInRGX "capel. s. Georgii in castro Dresden. Misnen. dioc."@la ;
    rdfs:subClassOf :Kapelle ;
    skos:definition "Eine Kapelle, die sich in einem Schloss befindet."@de ;
    skos:example "RG 10/2077: capel. s. Georgii in castro Dresden. Misnen. dioc."@la .

:Burggraf a owl:Class ;
    rdfs:label "Burggraf"@de ;
    :stringInRGX "burggravius"@la ;
    rdfs:subClassOf :Graf ;
    skos:definition "Ein Burggraf ist ursprünglich ein militärischer Befehlshaber über eine Burg; seine Stellung und Rechte konnten regional stark variieren und waren häufig mit anderen Herrschafts- oder Vogteirechten verbunden. Vgl. H. K. Schulze, „Burggraf, -schaft“, in: LexMA 2, Sp. 1048–1050."@de ;
    skos:example "RG II 01897: Fredericus burggravius Nurenberg. Bamberg. dioc. plen. 19 febr. 1399 L 68 201v."@la .

:Carlenus a owl:Class ;
    rdfs:label "Carlenus"@de,
        "karlinus"@la ;
    :stringInRG "karl."@la ;
    rdfs:subClassOf :Waehrung ;
    skos:altLabel "Carlinus"@de,
        "carlenus"@la ;
    skos:definition "Ein carlenus ist eine im RG vorkommende Währungseinheit."@de .

:Chigi_D_VIII_I a owl:Class ;
    rdfs:label "Chigi D VIII (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG V"^^xsd:string ;
    :stringInRG "Chigi D VIII"^^xsd:string ;
    rdfs:subClassOf :Kuriale_Ueberlieferungseinheit ;
    skos:definition "Chigi D VIII bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist."@de ;
    skos:editorialNote "Weitere Informationen sind nicht bekannt und werden auch nicht im RG V vermerkt. Es ist zuvermuten, dass die Fundstelle zur Reihe „Cod. Chigi“ bzw. \"Fondo Chigi\" gehört."@de .

:Chorherren_vom_Grossen_St_Bernhard a owl:Class ;
    rdfs:label "Chorherren vom Großen St. Bernhard"@de ;
    :stringInRG "Montisiovis"@la ;
    rdfs:subClassOf :Augustinerchorherren ;
    skos:definition "Die Chorherren vom Großen St. Bernhard sind ein religiöser Orden. Eine Gruppe von Kanonikern, die das Schweizer Hospiz auf dem Großen St. Bernhard betreiben (vgl. Hospice of the Canons Regular of St Augustine, Col du Grand-Saint-Bernard, Switzerland, https://database.factgrid.de/wiki/Item:Q1779182)."@de .

:Chorherren_vom_Hl_Grab a owl:Class ;
    rdfs:label "Chorherren vom Hl. Grab"@de ;
    :stringInRG "ord. sepulcri dominici"@la ;
    rdfs:subClassOf :Augustinerchorherren ;
    skos:definition "Die Chorherren vom Hl. Grab sind ein religiöser Orden.  \"Die Chorherren vom Heiligen Grab gehen auf das von Gottfried von Bouillon an der Jerusalemer Grabeskirche 1099 eingerichtete Kathedralkapitel zurück. 1114 forderte der Patriarch Arnulf von Choque die vita communis und die Annahme der Augustinusregel; 1122 von Calixtus II. bestätigt. Der hohe Rang der Grabeskirche und der dort verehrten Reliquien ermöglichten dem Orden den Erwerb von beträchtlichem Grundbesitz und die Gründung zahlreicher Niederlassungen im Heiligen Land und Syrien, aber auch in Süditalien, Südfrankreich und Spanien sowie später weiteren Teilen Europas. Nach dem Verlust von Jerusalem und Akkon befand sich das Haupthaus ab 1291 in Perugia. 1489 versuchte Papst Innozenz VIII. vergeblich, den Orden aufzulösen, der bis zur Säkularisation weiterbestand.\" (https://database.factgrid.de/wiki/Item:Q164935)"@de ;
    skos:example "RG VII 02605: Spiren. Prior et fr. domus ord. sepulcri dominici : de conf. ius patron. par. eccl. in Gunde(l)ßhem Spiren. dioc. (8 m. arg. ) p. Lodovicum com. de Wartenberg (Wirtenberg) donatum et unionem d. eccl. domui suo (30 m. arg. ) auct. ordin. incorp. 3 iul. 1455 S 482 119vs., L 498 205r-206v."@la .

:Cod_Barb_Lat_I a owl:Class ;
    rdfs:label "Cod. Barb. Lat. (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "Barb. lat."^^xsd:string,
        "Cod. Barb. lat."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Biblioteca Vaticana, Codices Barberiniani latini"@la ;
    skos:definition """Cod. Barb. Lat. bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Bände haben einen vielfältigen Inhalt und enthalten beispielsweise Abschriften älterer Dokumente oder Kanzleibücher (Libri cancellariae). (RG X S. XLII, RG VIII S. XXIII f.)"""@de ;
    skos:editorialNote """Barb. lat. (RG VIII)
Cod. Barb. lat. (RG IX, RG X)"""^^xsd:string .

:Cod_Cappon_I a owl:Class ;
    rdfs:label "Cod. Cappon. (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG X"^^xsd:string ;
    :stringInRG "Cod. Cappon."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Biblioteca Apostolica Vaticana, Codices Capponiani"^^xsd:string ;
    skos:definition """Cod. Cappon. bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Es handelt sich um eine Sammlung verschiedener Handschriften, die überwiegend aus dem 16. Jahrhundert stammen. (RG X S. XLIII)"""@de .

:Cod_Chigi_I a owl:Class ;
    rdfs:label "Cod. Chigi (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "Chigi"^^xsd:string,
        "Cod. Chigi"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "BV Fondo Chigi"^^xsd:string,
        "Biblioteca Vaticana, Fondo Chigi"^^xsd:string ;
    skos:definition """Cod. Chigi bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Er umfasst vorwiegend Verzeichnisse von Taxen (Gebühren für Pfründen) und stammt aus dem 16. Jahrhundert.  (RG X S. XLIII)"""@de ;
    skos:editorialNote """Chigi (RG VIII)
Cod. Chigi (RG IX, RG X)"""^^xsd:string .

:Cod_Ottob_Lat_I a owl:Class ;
    rdfs:label "Cod. Ottob. Lat. (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG X"^^xsd:string ;
    :stringInRG "Cod. Ottob. Lat."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Biblioteca Apostolica Vaticana, Codices Ottoboniani Latini"^^xsd:string ;
    skos:definition """Cod. Ottob. Lat. bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Sammlung umfasst überwiegend Papierhandschriften, die aus dem 16. Jahrhundert stammen. Da sie teilweise Vorarbeiten für Indizes beinhaltet, sind die Einträge dort mitunter ausführlicher. (Hermann Diener 1971 S. 314 f.)"""@de .

:Cod_Reg_Lat_I a owl:Class ;
    rdfs:label "Cod. Reg. Lat. (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG VI"^^xsd:string ;
    :stringInRG "Cod. Reg. lat."^^xsd:string,
        "Cod. Regin. lat."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Bibliotheca Vaticana. Codices Reginenses Latini"^^xsd:string ;
    skos:definition """Cod. Reg. Lat. bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Sammlung umfasst diverse Abschriften kurialer Dokumente, die aus dem 16. bis 18. Jahrhundert stammen. (RG IX S. XXXI)"""@de ;
    skos:editorialNote """Cod. Reg. lat. (RG VI);
Cod. Regin. lat. (RG IX)"""^^xsd:string .

:Cod_Urbin_Lat_I a owl:Class ;
    rdfs:label "Cod. Urbin. Lat. (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "Cod. Urbin. Lat."^^xsd:string,
        "Urb. lat."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Biblioteca Apostolica Vaticana, Codices Urbiniati Latini"^^xsd:string ;
    skos:definition """Cod. Urbin. Lat. bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Sammlung umfasst Handschriften des 17. Jahrhunderts, darunter beispielsweise Prunkabschriften von Briefen Papst Pius’ II. (RG VIII S. LIX)"""@de ;
    skos:editorialNote """Urb. lat. (RG VIII);
Cod. Urbin. Lat. (RG X)"""^^xsd:string .

:Cod_Vat_Lat_I a owl:Class ;
    rdfs:label "Cod. Vat. Lat. (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "Cod. Vat. lat."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Bibliotheca Vaticana, Codices Vaticani Latini"^^xsd:string ;
    skos:definition """Cod. Vat. Lat. bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Bände beinhalten beispielsweise Klerikerprovisionen oder Kanzleihefte. (RG X S. XLIII)"""@de .

:Cod_Vat_Ottob_lat_1443_I a owl:Class ;
    rdfs:label "Cod. Vat. Ottob. lat. 1443 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string ;
    :stringInRG "Ott."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:definition """Cod. Vat. Ottob. lat. 1443 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band enthält Bullen aus dem Pontifikat Urbans V. (RG II S. 7)"""@de .

:Cod_Vat_lat_6330_I a owl:Class ;
    rdfs:label "Cod. Vat. lat. 6330 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string ;
    :stringInRG "F"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:definition """Cod. Vat. lat. 6330 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band enthält Urkunden aus dem Pontifikat Urbans VI., wobei in der Regel konkrete Daten und Namensnennungen fehlen. (RG II S. 17)"""@de .

:Cod_Vat_lat_6952_s_XVII_I a owl:Class ;
    rdfs:label "Cod. Vat. lat. 6952, s. XVII (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string ;
    :stringInRG "R"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:definition """Cod. Vat. lat. 6952, s. XVII bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Dieser Band beinhaltet Regesten und Notizen aus den päpstlichen Registern. (RG II S. 17)
Er ist besonders wertvoll als Ersatzquelle für verlorengegangene Originalregister. (Hermann Diener 1971 S. 326)"""@de .

:Codices_Palatini_latini_I a owl:Class ;
    rdfs:label "Codices Palatini latini (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string ;
    :stringInRG "Palat. lat."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Biblioteca Vaticana, Codices Palatini latini"^^xsd:string ;
    skos:definition """Codices Palatini latini bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Bestände umfassen schwerpunktmäßig Briefabschriften. (RG VIII S. XLV)"""@de .

:Crociata_I a owl:Class ;
    rdfs:label "Crociata (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG VIII"^^xsd:string ;
    :stringInRG "Cr"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale I: Crociata"^^xsd:string ;
    skos:definition """Crociata bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Sie enthält unter anderen die Einnahmen und Ausgaben für den Kreuzzug gegen die Türken aus dem Zeitraum von November 1463 bis September 1464. (RG VIII S. XXV f.)"""@de .

:Dauerhafter_Kaplan a owl:Class ;
    rdfs:label "Dauerhafter Kaplan"@de ;
    :stringInRG "perp. cap."@la ;
    rdfs:subClassOf :Kaplan ;
    skos:definition "Ein dauerhafter Kaplan ist ein Kaplan, dessen Amt oder Dienstverhältnis als auf Dauer angelegt bezeichnet wird."@de ;
    skos:example "RG IX 01963: Heinricus Heger cler. Wormat. dioc. de capn. seu perp. vicar. ad alt. s. Jacobi in par. eccl. s. Amandi Wormat. (3 m. arg. ) vac. p.o. Nicolai Ysenberg 31. mai. 1466 S 595 233r. acol., perp. cap. ad alt. b. Katherine in par. eccl. in Hangenwißheym vulg. nunc. Wormat. dioc. , hactenus cur. pluribus an. secutus : de prom. ad omnes ord. extra temp., sola sign. 20. iun. 1466 S 596 231rs."@la .

:Dauerhafter_Pfarrvikar a owl:Class ;
    rdfs:label "Dauerhafter Pfarrvikar"@de ;
    :stringInRG "perp. vicar."@la ;
    rdfs:subClassOf :Pfarrvikar ;
    skos:definition "Ein dauerhafter Pfarrvikar ist ein Geistlicher, der einem für eine Pfarrei zuständigen Priester dauerhaft als Vertreter oder Gehilfe beigeordnet ist oder ihn dauerhaft ersetzt."@de ;
    skos:example "RG IX 01963: Heinricus Heger cler. Wormat. dioc. de capn. seu perp. vicar. ad alt. s. Jacobi in par. eccl. s. Amandi Wormat. (3 m. arg. ) vac. p.o. Nicolai Ysenberg 31. mai. 1466 S 595 233r. acol., perp. cap. ad alt. b. Katherine in par. eccl. in Hangenwißheym vulg. nunc. Wormat. dioc. , hactenus cur. pluribus an. secutus : de prom. ad omnes ord. extra temp., sola sign. 20. iun. 1466 S 596 231rs."@la .

:Degradation a owl:Class ;
    rdfs:label "Degradation"@de ;
    :stringInRG "degradatione"@la,
        "degradatus"@la ;
    rdfs:subClassOf :Zensurstrafe ;
    skos:definition "\"Bis zum 12. Jh. syn. mit dem Begriff der →Deposition verwendet und die Absetzung eines Klerikers - auch durch weltl. Richter - bezeichnend, wurde die D. seit ca. 1200 bis hin zum Liber Sextus (1298) neu definiert. Seitdem war sie die schwerste Strafe für einen →Kleriker, denn sie allein entzog ihm seine Privilegien. Zum Ärger weltl. Instanzen durften mit der D. gewöhnlich nur geistl. Vergehen geahndet werden: die Rückfälligkeit eines schon deponierten Klerikers (incorrigibilitas), der Widerstand gegen den eigenen Bf., die →Fälschung päpstl. Urk. und v. a. die →Häresie, außerdem - weil als häret. beurteilt - das Assassinat (heimtückischer →Mord mit religiösen Motiven), →Homosexualität sowie →Hexerei. Daher blieb die D. etwa von klerikalen Mördern oder Hochverrätern für Jahrhunderte ein Konfliktpunkt zw. weltl. und kirchl. Instanzen. Die D. betraf alle Kleriker außer den Papst; Ansätze, auch ihn zu degradieren, sind in der Kanonistik erst nach 1378 infolge des →Abendländ. Schismas zu erkennen. Seit →Bonifatius VIII. bestand die D. aus zwei Akten: der »degradatio verbalis« und der »degradatio realis« oder »actualis«. Während des ersteren, der das Gerichtsverfahren abschloß, wurde die D.ssentenz verkündet. Daran mußten, spätantiken Synodalbeschlüssen folgend, außer dem Degradator selbst - je nach dem →Weihegrad des Delinquenten - unterschiedl. viele Bf.e teilnehmen. Doch gab es von dieser Bestimmung schon seit →Gregor IX. →Dispense zur besseren Bekämpfung von Ketzern. Der zweite Akt bewirkte die reale D. und wurde von einem Bf., wahrscheinl. in einer Kirche, liturg. vollzogen und bes. seit dem 14. Jh. in Ordines beschrieben. Ihnen zufolge wurden, der frühma. Tradition entsprechend, dem Delinquenten zuerst nacheinander alle liturg. Geräte und Gewänder, die zum jeweiligen Weihegrad gehörten, entzogen. War der Bestrafte Priester oder Bf., so entfernte ihm der Degradator gewöhnl. auch das Fleisch von den Weihefingern mit einem Messer oder einer Glasscherbe. Allen Degradierten wurde schließlich mit einer Schere, Scherbe oder Schneide die →Tonsur abgekratzt, was dem Skalpieren nahekam. Zum Abschluß empfing den Degradierten der anwesende weltl. Richter zur Aburteilung. Die dabei obligator. Bitte seitens des Degradators, den Degradierten nicht zu töten oder zu verstümmeln, bildete gewöhnl. eine bloße Formalie, denn die meisten Bestraften waren Häretiker, denen schon Gregor IX. den Feuertod bestimmt hatte. Auch, daß der Papst einen Degradierten restituieren konnte und dieser den character indelebilis behielt, blieb meist reine Theorie, denn der D. folgte gewöhnl. sofort die Hinrichtung.\" (B. Schimmelpfennig, \"Degradation\", in: LexMA 3, Sp. 637-638)."@de ;
    skos:example "RG IV 10476: Maguntia aep.: et Trever. Colon. Salzeburg. Magdeburg. Bremen. Rigen. Strigon. et Gneznen. aep. ac Frising. Bamberg. Ratisbon. Patav. Olomuc. Cracov. Poznan. Luthomisl. et Nitricen. ep. necnon Romanorum Ungarie et Polonie reges et duces Bavarie Saxonie Austrie et Slesie ac Brandenburg. Misnen. et Moravie marchiones etc.: notitia sup. degradatione Conradi aep. Prag. 2 ian. 1426 V 358 156v."@la,
        "RG V 00284: Andreas Michaelis Wacien. dioc., propter hereseos, quos unac. nonnullis aliis regni Bohemie personis credidit, omn. s. ord. degradatus m. Jacobo de Marchia o. fr. min. in Ungaria et nonnullis aliis locis inquisitori, ut ipsum A. M. absolvat et restituat ad exec. s. ord. [MHI II 492, p. 151] 22. iul. 1437 V 366 242vss."@la .

:Dekan a owl:Class ;
    rdfs:label "Dekan"@de ;
    :stringInRG "dec."@la,
        "decan."@la ;
    :stringInRGX "decanus"@la ;
    rdfs:subClassOf :Stiftsamt_Leitung ;
    skos:definition "Ein Dekan ist ein leitender Amtsträger eines Dom- oder Stiftskapitels, dem die innere Leitung des Kapitels oblag. Im Verhältnis zum Propst, der offiziell als Leiter des Kapitels galt, war der Dekan vor allem für dessen interne Lenkung zuständig. Vgl. Wentz/Schwineköper 1,1, S. 134."@de ;
    skos:editorialNote "Die Abkürzung dec. ist kontextabhängig zu prüfen, da sie in Datumskontexten für den Monat Dezember stehen kann."@de ;
    skos:example "RG I 00472: Conradus de Onelspach eccl. Novimon. Herbip., dum viveret, decanus A 224 381."@la .

:Dekanat a owl:Class ;
    rdfs:label "Dekanat"@de ;
    :stringInRGX "dign. ruralis et decanatus nunc."@la ;
    rdfs:subClassOf :Archidiakonat ;
    skos:definition "Untergliederung eines Archidiakonats; nicht das Stiftsamt; Kontext entscheidet."@de ;
    skos:example "RG IX 03329: Johannes Ledebur scol. Osnaburg. dioc. qui vig. disp. sup. def. nat. (de mil. gen. s.s. ) s.c. capel. s. Jacobi in civit. Osnaburg. obtin. cler. Osnaburg. dioc.: de par. eccl. in Hofewynkel Monast. dioc. dign. ruralis et decanatus nunc. (4 m. arg. ) vac. p.o. Luderii Beke quam Henricus Hachmester p. an. occupavit 16. febr. 1465 S 579 142rs."@la .

:Denar a owl:Class ;
    rdfs:label "Denar"@de,
        "denarius"@la ;
    :stringInRG "den."@la ;
    rdfs:subClassOf :Waehrung ;
    skos:definition "Ein Denar ist eine im RG vorkommende Währungseinheit, die in lateinischen Texten als denarius den Pfennig bezeichnet. Vgl. P. Berghaus, „Denar“, in: LexMA 3, Sp. 694."@de ;
    skos:example "RG VI 00256: Antonius (de Goppo) dec. eccl. Tergest. quitt. sup. serv. (158 fl. auri de cam. 16 sol. 8 den. ) 30. iul. 1451 OS 77 93v."@la .

:Deposition a owl:Class ;
    rdfs:label "Deposition"@de ;
    rdfs:subClassOf :Zensurstrafe ;
    skos:definition "\"Bezeichnung für die Absetzung eines Delinquenten im weltl. und kirchl. Bereich (oft syn. mit →Degradation), im 13. Jh. im Zuge der Fixierung des kirchl. Strafrechts kirchenrechtl. neu definiert. Spätestens seit dem →Liber Sextus (1298) galt die D. als härteste Strafe für Kleriker, die wegen krimineller (Raub, Mord, Entführung) oder geistl. Vergehen (Zölibatsbruch, Simonie) verurteilt wurden. Sie bestand aus dem Verlust von Amt und Pfründe und hatte die theoretisch lebenslängl. Haft - meist in einem Kl. - zur Folge. Doch verlor der Deponierte nicht seine klerikalen →Privilegien, zu geistl. Aufgaben wie Breviergebet war er weiterhin verpflichtet. Angesichts der Todesstrafe, die Laien bei Mord oder Raub zu erwarten hatten, waren geistl. Verbrecher gegenüber den Laien bevorzugt. Und wegen der oft milden Haft wurden viele Deponierte rückfällig. Daher forderten weltl. Instanzen häufig statt der D. die Degradation bei von Klerikern verübten kriminellen Delikten.\" (B. Schimmelpfennig, \"Deposition, 1. Absetzung eines Delinquenten\", in: LexMA 3, Sp. 708)"@de .

:Depositoria_generale_I a owl:Class ;
    rdfs:label "Depositoria generale (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string ;
    :stringInRG "DG"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale Primo: Depositoria generale"^^xsd:string ;
    skos:definition """Depositoria generale bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Reihe umfasst Geschäftsbücher der Depositare (Bankiers, bei denen die päpstliche Kammer den Großteil ihrer Barmittel deponierte). (RG IX S. XXXV)"""@de .

:Deputation a owl:Class ;
    rdfs:label "Deputation"@de ;
    :stringInRG "deput."@la ;
    :stringInRGX "deputatio"@la ;
    rdfs:subClassOf :Beauftragung ;
    skos:definition "Eine Deputation bezeichnet die Einsetzung einer Vertretung, durch die eine Person oder Personengruppe bevollmächtigt wird, eine Instanz zeitlich oder sachlich begrenzt nach außen zu vertreten."@de ;
    skos:example "RG VIII 04732 - Paulus Buse decr. doct. , prep. eccl. s. Mauricii in Hallis can. reg. o. s. Aug. Magdeburg. dioc.de indulg. 7 an. c. lic. deput. confess. 17. decb. 1461 S 548 54rss."@la .

:Deutscher_Orden a owl:Class ;
    rdfs:label "Deutscher Orden"@de ;
    :stringInRG "ord. b. Marie Theutonicorum"@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Der Deutsche Orden ist ein religiöser Orden. \"Die 1189/90 während des 3. Kreuzzuges von deutschen, besonders Lübecker und Bremer Bürgern vor Akko gegründete Hospitalbruderschaft wurde 1198/99 durch päpstliche Bestätigung in einen Ritterorden umgewandelt, der von mächtigen deutschen Kreuzfahrern aus dem Umfeld der staufischen Könige und von diesen selbst gefördert wurde. Die Stiftungsaufgaben des Ordens waren der Kampf gegen die Heiden und die Pflege verwundeter Kämpfer. Das Heilige Land ausgenommen, lagen die wichtigsten Besitzungen des Ordens im römisch-deutschen Reich. Der Deutsche Orden war in Häuser (Kommenden) und Provinzen (Balleien) gegliedert. An seiner Spitze stand der Hochmeister. Dem Orden gehörten sowohl Priesterbrüder (aus nichtadeligen Familien) als auch Ritterbrüder (zunächst aus führenden städtischen Familien, seit dem Ende des Mittelalters nur aus adeligen Familien) sowie Ordensschwestern, Halb- und Laienbrüder an.\" (https://database.factgrid.de/wiki/Item:Q147168)"@de .

:Diakon a :Hoehere_Weihegrade,
        owl:NamedIndividual ;
    rdfs:label "Diakon"@de ;
    :stringInRG "diac."@la ;
    skos:definition "Ein Diakon ist ein Kleriker mit Diakonatsweihe, die im späten Mittelalter als unterste der höheren Weihen und als notwendige Vorstufe zum Priesteramt galt. Seit 1311 konnte die Diakonatsweihe ab einem Mindestalter von 20 Jahren empfangen werden; sie folgte auf den Subdiakonat und verpflichtete zu klerikalem Leben, insbesondere Zölibat und Breviergebet, sowie zur baldigen Priesterweihe, konnte bei spätmittelalterlichen Kanonikern und erwählten Bischöfen aber auch als Zwischenstellung oder Warteposten dienen. Vgl. Hergemöller, „Diakon, Diakonat“, in: LexMA 3, Sp. 941–943."@de ;
    skos:editorialNote "Kombinationen aus Kleriker- oder Weihegradangabe und Diözese, z. B. cler. Colon. dioc., acol. Colon. dioc., subdiac. Colon. dioc., diac. Colon. dioc. oder presb. Colon. dioc., bezeichnen im RG-Kontext die Inkardination, also die Diözese, in der der Kleriker den genannten Grad empfangen hat; sie bezeichnen nicht notwendig seinen aktuellen Aufenthalts-, Amts- oder Wirkungsort."@de .

:Dioezesanbischof a owl:Class ;
    rdfs:label "Diözesanbischof"@de ;
    :stringInRGX "ordinarius"@la ;
    rdfs:subClassOf :Bischof ;
    skos:definition "Ein Diözesanbischof ist der für die geistliche und organisatorische Leitung einer Diözese zuständige Bischof."@de ;
    skos:editorialNote "Der reguläre Bischof einer Diözese heißt entweder explizit ordinarius oder weiter episcopus; in letzterem Fall handelt es sich immer dann um einen Diözesanbischof, wenn das Bistum keine Erzbistum ist."@de .

:Dioezese_Aquileja a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Aquileja"@de ;
    :stringInRG "Aquileg. dioc."@la .

:Dioezese_Augsburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Augsburg"@de ;
    :stringInRG "August. dioc."@la .

:Dioezese_Bamberg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Bamberg"@de ;
    :stringInRG "Bamberg. dioc."@la .

:Dioezese_Basel a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Basel"@de ;
    :stringInRG "Basil. dioc."@la .

:Dioezese_Brandenburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Brandenburg"@de ;
    :stringInRG "Brandenburg. dioc."@la .

:Dioezese_Bremen a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Bremen"@de ;
    :stringInRG "Bremen. dioc."@la .

:Dioezese_Breslau a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Breslau"@de ;
    :stringInRG "Wratislav. dioc."@la .

:Dioezese_Brixen a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Brixen"@de ;
    :stringInRG "Brixin. dioc."@la .

:Dioezese_Chiemsee a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Chiemsee"@de ;
    :stringInRG "Chiem. dioc."@la .

:Dioezese_Chur a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Chur"@de ;
    :stringInRG "Cur. dioc."@la .

:Dioezese_Dorpat a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Dorpat"@de ;
    :stringInRG "Tarbat. dioc."@la .

:Dioezese_Eichstaett a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Eichstätt"@de ;
    :stringInRG "Eistet. dioc."@la .

:Dioezese_Ermland a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Ermland"@de ;
    :stringInRG "Warmien. dioc."@la .

:Dioezese_Freising a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Freising"@de ;
    :stringInRG "Frising. dioc."@la .

:Dioezese_Gnesen a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Gnesen"@de ;
    :stringInRG "Gneznen. dioc."@la .

:Dioezese_Gurk a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Gurk"@de ;
    :stringInRG "Gurc. dioc."@la .

:Dioezese_Halberstadt a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Halberstadt"@de ;
    :stringInRG "Halberstad. dioc."@la .

:Dioezese_Havelberg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Havelberg"@de ;
    :stringInRG "Havelberg. dioc."@de .

:Dioezese_Hildesheim a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Hildesheim"@de ;
    :stringInRG "Hildesem. dioc."@la .

:Dioezese_Kammin a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Kammin"@de ;
    :stringInRG "Camin. dioc."@la .

:Dioezese_Koeln a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Köln"@de ;
    :stringInRG "Colon. dioc."@la .

:Dioezese_Konstanz a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Konstanz"@de ;
    :stringInRG "Constant. dioc."@la .

:Dioezese_Krakau a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Krakau"@de ;
    :stringInRG "Cracov. dioc."@la .

:Dioezese_Kulm a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Kulm"@de ;
    :stringInRG "Culm. dioc."@la .

:Dioezese_Kurland a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Kurland"@de ;
    :stringInRG "Curon. dioc."@la .

:Dioezese_Lausanne a owl:NamedIndividual ;
    rdfs:label "Diözese Lausanne"@de ;
    :stringInRG "Lausan. dioc."@la .

:Dioezese_Lavant a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Lavant"@de ;
    :stringInRG "Lavant. dioc."@la .

:Dioezese_Lebus a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Lebus"@de ;
    :stringInRG "Lubuc. dioc."@la .

:Dioezese_Leslau a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Leslau"@de ;
    :stringInRG "Wladislav. dioc."@la .

:Dioezese_Luebeck a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Lübeck"@de ;
    :stringInRG "Lubic. dioc."@la .

:Dioezese_Luettich a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Lüttich"@de ;
    :stringInRG "Leod. dioc."@la .

:Dioezese_Magdeburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Magdeburg"@de ;
    :stringInRG "Magdeburg. dioc."@la .

:Dioezese_Mainz a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Mainz"@de ;
    :stringInRG "Magunt. dioc."@la .

:Dioezese_Meissen a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Meißen"@de ;
    :stringInRG "Misnen. dioc."@la .

:Dioezese_Merseburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Merseburg"@de ;
    :stringInRG "Merseburg. dioc."@la .

:Dioezese_Metz a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Metz"@de ;
    :stringInRG "Meten. dioc."@la .

:Dioezese_Minden a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Minden"@de ;
    :stringInRG "Minden. dioc."@la .

:Dioezese_Muenster a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Münster"@de ;
    :stringInRG "Monast. dioc."@la .

:Dioezese_Naumburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Naumburg"@de ;
    :stringInRG "Nuemburg. dioc."@la .

:Dioezese_Oesel a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Ösel"@de ;
    :stringInRG "Osil. dioc."@la .

:Dioezese_Olmuetz a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Olmütz"@de ;
    :stringInRG "Olomuc. dioc."@la .

:Dioezese_Osnabrueck a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Osnabrück"@de ;
    :stringInRG "Osnaburg. dioc."@la .

:Dioezese_Paderborn a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Paderborn"@de ;
    :stringInRG "Paderburn. dioc."@la .

:Dioezese_Passau a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Passau"@de ;
    :stringInRG "Patav. dioc."@la .

:Dioezese_Pomesanien a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Pomesanien"@de ;
    :stringInRG "Pomezan dioc."@la .

:Dioezese_Posen a owl:NamedIndividual ;
    rdfs:label "Diözese Posen"@de ;
    :stringInRG "Poznan. dioc."@la .

:Dioezese_Prag a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Prag"@de ;
    :stringInRG "Prag. dioc."@la .

:Dioezese_Ratzeburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Ratzeburg"@de ;
    :stringInRG "Razeburg. dioc."@la .

:Dioezese_Regensburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Regensburg"@de ;
    :stringInRG "Ratisbon. dioc."@la .

:Dioezese_Reval a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Reval"@de ;
    :stringInRG "Reval. dioc."@la .

:Dioezese_Riga a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Riga"@de ;
    :stringInRG "Rigen. dioc."@la .

:Dioezese_Roskilde a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Roskilde"@de ;
    :stringInRG "Roskild. dioc."@la .

:Dioezese_Salzburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Salzburg"@de ;
    :stringInRG "Salzeburg. dioc."@la .

:Dioezese_Samland a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Samland"@de ;
    :stringInRG "Sambien. dioc."@la .

:Dioezese_Schleswig a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Schleswig"@de ;
    :stringInRG "Sleswic. dioc."@la .

:Dioezese_Schwerin a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Schwerin"@de ;
    :stringInRG "Zwerin. dioc."@la .

:Dioezese_Seckau a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Seckau"@de ;
    :stringInRG "Seccov. dioc."@la .

:Dioezese_Sitten a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Sitten"@de ;
    :stringInRG "Sedun. dioc."@la .

:Dioezese_Speyer a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Speyer"@de ;
    :stringInRG "Spiren. dioc."@la .

:Dioezese_Strassburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Straßburg"@de ;
    :stringInRG "Argent. dioc."@la .

:Dioezese_Trient a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Trient"@de ;
    :stringInRG "Trident. dioc."@la .

:Dioezese_Trier a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Trier"@de ;
    :stringInRG "Trever. dioc."@la .

:Dioezese_Triest a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Triest"@de ;
    :stringInRG "Tergest. dioc."@la .

:Dioezese_Utrecht a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Utrecht"@de ;
    :stringInRG "Traiect. dioc."@la .

:Dioezese_Verden a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Verden"@de ;
    :stringInRG "Verden. dioc."@la .

:Dioezese_Worms a owl:NamedIndividual ;
    rdfs:label "Diözese Worms"@de ;
    :stringInRG "Wormat. dioc."@la .

:Dioezese_Wuerzburg a :Dioezese,
        owl:NamedIndividual ;
    rdfs:label "Diözese Würzburg"@de ;
    :stringInRG "Herbip. dioc."@la .

:Dispens a owl:Class ;
    rdfs:label "Dispens"@de ;
    :stringInRG "disp."@la ;
    :stringInRGX "dispensationes"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Dispens ist die aus Erbarmen, Notwendigkeit oder zum Wohl der Kirche gewährte Befreiung von einer kirchenrechtlichen Norm im Einzelfall, durch die eine Abweichung von dem sonst Gebotenen oder Verbotenen erlaubt wird; sie ist durch göttliches Recht und die guten Sitten begrenzt. Vgl. C. G. Fürst, „Dispens“, in: LexMA 3, Sp. 1113–1114."@de ;
    skos:editorialNote """- disp. hat 12.400 Treffer (Bd. 1-9)
- taucht in einer kleinen Zahl auch ausgeschrieben (also nicht: disp.) auf: RG I 00063, RG I 02184, RG II 02005, RG V 01952, RG V 01996, RG IX 01031, RG IX 02888
- und noch seltener mit "dispens.": RG I 00219, RG I 02711 (2x)

Bezieht sich auf Objekte:
- Fastenvorschriften
- Weihe_Frist
- Besuchspflicht_Papst
- Weihaufschub
- Körperlicher_Mangel
- Mindestalter_Mangel
- Herzensmilde_Mangel
- Eheliche_Geburt_Mangel
- Ehehindernis
- Irregularität
- Inhabilität
- Pfründenhäufung
- Pfründenresignation

Andere:
- Residenzpflicht"""@de ;
    skos:example "RG VIII 00022: Adam Smol(l) de Swabach (Swobach) o. fr. herem. s. Aug. in conv. Nurenberg. Bamberg. dioc. prof., Alberti ducis Austrie cap. supplic. d. Alberto de disp. ad quodcumque benef. et de committ. Johanni ep. Eistet. ad disp. de una par. eccl. 26. iul. 1459 S 519 241v, L 544 49rs., 185rs. ( def. )."@la,
        "RG X 2987: [...] referens quod secum sup. def. nat. (de cler. soluto ex utr. par. de nob. et mil. gen. et soluta) ut ad omnes ord. promoveri et c. c. benef. obtin. val. disp. fuit cuius vig. ad omnes min. ord. prom. fuit et vig. gr. expect. vicar. ad alt. ss. Crucis et Odalrici in eccl. s. Patrocli Susacien. Colon. dioc. in forma paup. acc. et quod deinde ad quecumque compat. benef. c. lic. perm. disp. fuit et quod sibi quod in litt. nullam de d. def. nat. mentionem facere teneretur conc. fuit et quod ipse post obtentas dd. dispensationes plures impetrationes fecit et gr. expectativas habuit quarum vig. certa benef. assec. fuit et sup. aliquibus litig. in Rota quod- que in prima disp. p. penit. expeditam express. fuit de soluto et soluta in aliis vero a papa emanatis narratum est de cler. soluto ex utr. nob. mil. gen. procreato genitus et soluta: de decl. dd. litt. perinde val. acsi in primis litt. de d. def. nat. mentio facta fuisset 26. iun. 84 S 839 162r."@la,
        """facultas dispensandi:

RG I 00219: […] diverse fac.: concedendi 20 personis rem. plen., disp. cum 20 viris et mulier. super 4 consang. et affin. grad., necnon absolv. ab excom., disp. cum 60 personis super def. nat., absolv. 60 personas ab excom. sent., recipiendi resignationem benef. et conferendi aliis 31 aug. 1386 A 242 87-89v."""@la,
        """prorogatio dispensationis:

RG II 03739: […] prorog. disp. sup. non prom. conc. a Wenceslao ep. Wratislav. […]"""@la .

:Distributiones_bullarum_I a owl:Class ;
    rdfs:label "Distributiones bullarum (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG X"^^xsd:string ;
    :stringInRG "DB"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Camera Apostolica, Distributiones bullarum"@la ;
    skos:definition """Distributiones bullarum bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Sie umfasst Dokumente der päpstlichen Finanzbehörde, in denen beispielsweise die unter den Notaren aufgeteilten Gebühren festgehalten wurden. Die erhaltenen Dokumente decken den Zeitraum von ca. 1478 bis 1487 ab. (RG X S. XLIV)"""@de .

:Diversa_Cameralia_I a owl:Class ;
    rdfs:label "Diversa Cameralia (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string,
        "RG III"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "DC"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Diversa Cameralia"@la ;
    skos:definition """Diversa Cameralia bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Serie beinhaltet, wie der Name andeutet, eine sehr heterogene Sammlung verschiedenartiger Dokumente, darunter zahlreiche Urkunden, wobei die Bände vereinzelt auch leere Seiten enthalten. (RG VIII S. XXVI)

Sie sind hauptsächlich in den Avignonesischen Registern und den Collectoriae Camerae zu finden. (Fink 1943 S. 45)"""@de ;
    skos:editorialNote "Im RG II werden diese als spezielle Kammerregister bezeichnet."^^xsd:string .

:Doktorat a owl:Class ;
    rdfs:label "Doktorat"@de ;
    :stringInRG "doct."@la ;
    :stringInRGX "doctor"@la,
        "doctoratus"@la,
        "gradus doctoralis"@la ;
    rdfs:subClassOf :Akademischer_Grad ;
    skos:definition "Das Doktorat ist ein universitärer Grad, der in der Regel auf das Lizentiat folgte, keine zusätzlichen Studien voraussetzte und durch eine protokollarische Zeremonie mit Rede, Verleihung der Doktorinsignien sowie einer oder mehreren feierlichen Disputationen erworben wurde. Es berechtigte zum Eintritt in das collegium doctorum und gegebenenfalls zur Ausübung der universitären Lehre; dabei konnten doctores regentes mit regulärer Lehrtätigkeit von doctores non regentes ohne entsprechende Lehrfunktion unterschieden werden. Vgl. J. Verger, „Doctor, doctoratus“, in: LexMA 3, Sp. 1155–1156."@de ;
    skos:example "Doktor beider Rechte: utr. iur. doct.  (RG 2/14)"@la,
        "Doktor der Medizin: doct. in med. (RG 4/113)"@la,
        "Doktor der Theologie: theol. ... doct. (RG 2/8962)"@la,
        "Doktor des kanonischen Rechts: decr. doct. (RG 2/90)"@la,
        "Doktor des weltlichen Rechts: legum doct. (RG 2/197)"@la,
        "Doktor in Geisteswissenschaften: art. doct. (RG 2/8962)"@la .

:Dominikaner a owl:Class ;
    rdfs:label "Dominikaner"@de ;
    :stringInRG "o. pred."@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Dominikaner sind ein religiöser Orden. \"Der Dominikanerorden ist ein vom hl. Dominikus († 1221) im Jahr 1215 in Toulouse gegründeter Orden, der sich der Augustinusregel verpflichtete. Zu den Neuerungen dieses Ordens gehörten die lebenslange Verpflichtung zum Studium der Theologie und zur Predigt. Insbesondere durch die Ausweitung des Predigtmandats auf die gesamte Christenheit trug der Orden zur einer Veränderung des kirchlichen Pastorals bei, denn bis zu diesem Zeitpunkt war das Predigeramt allein den Bischöfen vorbehalten. Ferner wurde 1220 ein striktes Besitzlosigkeitsgebot in die Konstitutionen aufgenommen. Neben der Armut wurde auch die Askese des Studiums zur Buße gezählt. Mit der Verbindung von Kontemplation und Aktion sowie Mönchtum und Priestertum wurden die Dominikaner zum Vorbild anderer Bettelorden. Zunächst ließ sich der Orden in wichtigen Städten nieder, seit der 2. Hälfte des 13. Jahrhunderts auch in kleineren. Um 1220/50 verbreitete sich der Orden stark in Italien und Frankreich, ein zweiter Ausbreitungsschub 1270/1300 führte besonders in Mittel- und Nordeuropa zur Gründung neuer Konvente. Im Zuge der Reformation verlor der Orden seine Niederlassungen in den protestantischen Gebieten, während er in den katholischen Regionen im Rahmen der Gegenreformation deutlich anwuchs. Die Säkularisation führte zum Niedergang des Ordens in Deutschland und Frankreich und in Teilen auch in Italien.\" (https://database.factgrid.de/wiki/Item:Q164200)"@de .

:Domstift a owl:Class ;
    rdfs:label "Domstift"@de ;
    :stringInRGX "eccl. Magdeburg."@la ;
    rdfs:subClassOf :Stift ;
    skos:definition "Ein Domstift ist ein Stift an der Kathedrale eines Bischofs."@de ;
    skos:editorialNote "Wenn eine Kirche nur mit Kathedralorten benannt ist (eccl. Nuemburg. oder nur Nuemburg.), dann handelt es sich um eine Pfründe an der Domkirche."@de ;
    skos:example "Domstift Magdebu: RG IV 00276: Alcetus Vorden de Campis cler. Traiect. in curia presens de can. et preb. in eccl. Magdeburg. vac. p. o. Johannis Mollendorp, n. o. altaribus ss. Antonii et Catherine 26 aug. 1427 S 211 265v."@la .

:Dorf a owl:Class ;
    rdfs:label "Dorf"@de ;
    :stringInRGX "villa"@la ;
    rdfs:subClassOf :Ort ;
    skos:definition "Ein Dorf ist eine Gruppensiedlung im ländlichen Raum."@de ;
    skos:example "RG III 00018: Bertoldus de Wunnecke m. prov. super capel. b. Marie Virg. in villa Leyerswilr Magunt. dioc. ( n. o. can. et preb. eccl. s. Symeonis Trever. et s. Paulini e. m. Trever., eccl. par. de Maruilla Trever. dioc. ) perm. facta cum Conrado Ciuis de Pingwea super vic. in eccl. Trever. ( n. o. vic. in eccl. b. Marie ad Gradus Magunt. ) 20 mart. 1410 L 138 249."@la .

:Dukat a owl:Class ;
    rdfs:label "Dukat"@de,
        "ducatus"@la ;
    :stringInRG "adc."@la,
        "duc. adc."@la,
        "duc. auri"@la ;
    rdfs:subClassOf :Waehrung ;
    skos:definition "Ein Dukat ist eine im RG vorkommende Währungseinheit, die auf eine seit 1284 in Venedig geprägte Goldmünze, die Zechine, zurückgeht. Die Bezeichnung wird von ducatus in der Münzumschrift abgeleitet; seit 1325 wurde der Dukat auch in Ungarn geprägt und verbreitete sich vom ausgehenden Mittelalter an weiter nach Westen. Vgl. P. Berghaus, „Dukat“, in: LexMA 3, Sp. 1445."@de .

:Ehe a owl:Class ;
    rdfs:label "Ehe"@de ;
    :stringInRG "matrim."@la,
        "matrimonialiter"@la ;
    :stringInRGX "matrimonium"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Die Ehe ist eine kirchlich anerkannte und geregelte Verbindung zwischen einem Mann und einer Frau, die als dauerhaftes Personenverhältnis mit spezifischen Rechten und Pflichten verstanden wird."@de ;
    skos:example "RG IX 00154: […] absol. a matrim. c. gentili et quasi pagano contracto […]"@la,
        "RG IX 00154: […] de lic. contrahendi matrim. c. alio viro […]"@la,
        "RG V 01094: […] de decl. nullitatis d. matrim. […]"@la .

:Ehehindernis a owl:Class ;
    rdfs:label "Ehehindernis"@de ;
    :stringInRG "disp. sup. matrim."@la ;
    :stringInRGX "impedimento affinitatis"@la,
        "impedimento cognationis spirit."@la,
        "impedimento consang."@la,
        "impedimento consang. et affin."@la,
        "impedimento matrim."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition """Ein Ehehindernis bezeichnet einen kirchenrechtlichen Umstand, der das Zustandekommen einer Ehe verbietet. "Diese Dispens wird auch in der Kanzlei (häufiger jedoch in der Pönitentiarie) erteilt. Wichtig ist hier die Angabe des Verwandtschaftsgrades (Blutsverwandtschaft:
consanguinitas, Verschwägerung: affinitas, geistige Verwandtschaft: cognatio spir.)" (RG Bearbeitungshinweise, S. 52f.)"""@de ;
    skos:example "RG I 00976: […] disp. super impedimento consang. pro matrimonio contrahendo […]"@la,
        "RG II 01977: […] disp. sup. matrim. […]"@la,
        "RG X ...: […] Johannes de Sonnvich […] de disp. sup. impedimento matrim. in 3. affinitatis gradu"@la,
        "RG X...: […] Johannes Hausner […] de disp. sup. matrim. contracto, n. o. impedimento 2. gradus affinitatis quia quond. Johannes Rieder d. Margarite primus maritus fuit filius sororis patris d. Johannis H., p. breve"@la .

:Eheliche_Geburt_Mangel a owl:Class ;
    rdfs:label "Eheliche Geburt Mangel"@de,
        "defectus natalium"@la ;
    :stringInRG "def. nat."@la,
        "def. natalium"@la ;
    rdfs:subClassOf :Mangel ;
    skos:definition "Kirchlicher Stand bzw. Ehestatus der Eltern in Klammern; Abkürzungen für den Status der Eltern, z. B.: s. = solutus / soluta (Ledige/r)"@de ;
    skos:example "RG III 00064: […] disp. super def. nat. (de aep. et moniale o. s. B.) […]"@la .

:Ehrenkaplan a owl:Class ;
    rdfs:label "Ehrenkaplan"@de ;
    :stringInRG "cap. hon."@la ;
    rdfs:subClassOf :Kaplan ;
    skos:definition "Ein Ehrenkaplan ist ein Kaplanentitel, der als päpstlicher Ehrentitel verliehen wird."@de ;
    skos:example "RG II 00113: Johannes de Appeldornenbeke can. mon. Cappenberg. Prem. o. Monast. dioc. cap. hon. 15 apr. 1383 K 22v."@la .

:Einfache_Provision a owl:Class ;
    rdfs:label "Einfache Provision"@de,
        "provisio"@la ;
    :stringInRG "prov."@la ;
    :stringInRGX "provisio"@la ;
    rdfs:subClassOf :Pfruendenvergabe ;
    skos:definition "Eine einfache Provision ist eine kanonische Verleihung eines Kirchenamtes oder Benefiziums durch die zuständige kirchliche Autorität an eine bestimmte Person. Die Provision umfasst die Auswahl des Kandidaten (designatio personae), die Amtsübertragung (collatio officii) und bei Benefizien auch die Besitzergreifung bzw. Besitzeinweisung (investitura); die Weihe ist kein Teil der Provision. Vgl. R. Puza, „Provision“, in: LexMA 7, Sp. 285–286."@de ;
    skos:example "RG III 01912: Rudolfus abb. mon. in Wormbach Patav. dioc. executor de prov. super can. et preb. ac prepos. eccl. Olomuc. pro mag. Wenceslao Thyem not. ap. sed. 10 dec. 1414 L 178 6."@la,
        "cassatio provisionis: RG II 02401: […] et cass. prov. de eisdem can. et preb. Henrico de Berghem cler. Colon. conc. […]"@la .

:Einsetzung_in_den_Pfruendenbesitz a owl:Class ;
    rdfs:label "Einsetzung in den Pfründenbesitz"@de,
        "introductio"@la ;
    :stringInRG "introduc."@la ;
    :stringInRGX "introductus"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Einsetzung in den Pfründenbesitz ist ein Mandat zur tatsächlichen Einführung einer berechtigten Person in den Besitz einer Pfründe oder eines damit verbundenen Amtes."@de ;
    skos:example "RG II 00020: […] m. introduc. in posses. can. et preb. eccl. s. Lebuini […] proc. mag. Johannes de Kenswilse, mag. Giselbertus Bot, mag. Rotgherus Swansbote […]"@la .

:Einwohner a owl:Class ;
    rdfs:label "Einwohner"@de ;
    :stringInRG "opid."@la ;
    :stringInRGX "civis"@la,
        "incola"@la,
        "opidanus"@la,
        "oppidanus"@la ;
    rdfs:subClassOf :Personenzuschreibung ;
    skos:definition "Ein Einwohner ist eine Person, die in einer Stadt, einem Dorf oder einer befestigten Siedlung ansässig ist; hierfür können im Quellenmaterial Bezeichnungen wie incola, oppidanus oder civis verwendet werden. Vgl. G. Köbler, „oppidum“, in: LexMA 6, Sp. 1418."@de ;
    skos:editorialNote "Die Unterscheidung zwischen Einwohnern einer Stadt mit Stadtrecht, eines Dorfes oder einer befestigten Siedlung ist anhand der Bezeichnungen nicht immer eindeutig möglich. Insbesondere aus oppidum oder oppidanus lassen sich nicht in jedem Fall städtische Merkmale erschließen."@de ;
    skos:example "civis: RG 4/68: Agnes uxor Reynhardi de Praga civis Wratislav. rem. plen. 22 mart. 1430 L 297 305v."@la,
        "incola: RG 6/4565: Nicolaus Rokoch incola op. Machlinen. Cameracen. dioc. de causa matrim. contra Elizabetham Kistenmekers mul. in civit. Colon. 13. apr. 1450 S 442 199rss, L 458 168vss."@la,
        "opidanus: RG 7/27: Alardus de Linczenich laic. opid. op. Aquen. Leod. dioc., p. Gertrudim filiam Cristiani de Hergenrade laic. opid. d. op. falso de matrim. contracto coram 12 scabinis sinodalibus d. op. in causam tractus m. cant. eccl. b. Marie Aquen. d. dioc. quatenus causam decidat, n. o. sent. d. scabinorum 7 iul. 1457 L 525 28rs."@la .

:Erbschaft a owl:Class ;
    rdfs:label "Erbschaft"@de ;
    :stringInRGX "bona hereditaria"@la,
        "hereditas"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Eine Erbschaft bezeichnet den Übergang von Vermögen, ggf. auch von Rechten und Pflichten, einer verstorbenen Person auf eine oder mehrere andere Personen."@de ;
    skos:example "RG 4/40: Adolphus dux Cliven. et comes de Marka m. procedendi in causa inter ipsum et Gerardum eius fratrem domic. Colon. dioc. sup. hereditatis divisione 15 dec. 1426 L 269 129v."@la .

:Erlaubnis_concessio a owl:Class ;
    rdfs:label "Erlaubnis (concessio)"@de ;
    :stringInRG "conc."@de ;
    :stringInRGX "concessio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine concessio ist eine päpstliche Gewährung oder Bewilligung, durch die im Einzelfall eine Begünstigung oder Erlaubnis eingeräumt wird. Im RG wird der Begriff breit verwendet und kann je nach Kontext mit inhaltlich engeren Begriffen wie licentia, dispensatio oder facultas überlappen."@de ;
    skos:editorialNote """Bezieht sich auf Objekte:
- Stundengebet
...

Andere:
- Geldzahung
..."""@de ;
    skos:example "RG VI 00070: […] de conc., quod in loc. Herbip. dioc. comitatus de Brawneck ab ipso empti iure patron. uti et decimas percip. valeat […]"@la,
        """facultas concedendi (licentiam docendi):

RG I 01738: […] div. facultates sc. […]  concedendi licentiam docendi […]"""@la,
        """facultas concedendi (rem. plen.):

RG I 00219: […] diverse fac.: concedendi 20 personis rem. plen. […]"""@la .

:Erlaubnis_licentia a owl:Class ;
    rdfs:label "Erlaubnis (licentia)"@de ;
    :stringInRG "lic."@la ;
    :stringInRGX "licentia"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine licentia ist eine ausdrücklich erteilte päpstliche Genehmigung, durch die eine ansonsten verbotene, zustimmungspflichtige oder nicht ohne Weiteres zulässige Handlung im Einzelfall rechtmäßig vorgenommen werden darf."@de ;
    skos:editorialNote """Vgl. Concessio und Facultas.

Bezieht sich auf Objekte:
- Tragaltar
- Interdikt
- Beichtvater
- Ehe
- Klostereintritt
- Klosterwechsel
- Ordenswechsel
- Verschweigen_Geburtsdefekt
- Nutzung_Insignien
- Bautätigkeit
- Beichtenhören
- Studium
- Messefeier_vor_Tagesanbruch
- Stundengebet
- Gebäudeabriss
- Pfründentausch
- Pfründenresignation
- Weihe_Frist
- Pfründenweitergabe
- Konsekration
- Konzileinberufung
- Segenerhalt
- Publikation_Zensurstrafe
- Ungehorsam
- Amtsübernahme
- Verleihungsrecht_Doktorat (?)
- Pfründe_behalten

Bezieht sich auf Gnaden:
- Kassation
- Vereinigung (incorporatio)

Andere:
- Zeuge
- Residenzpflicht"""@de ;
    skos:example "RG I 00692: Ferricus (Ind. lic. acceptandi ac annectendi unum ex prioratibus ad abbatis istius mon. collationem pertinentem, si vacat 19 mai. 1388 A 253 488 V 299 99."@la,
        "RG IX 00518: Bernardus (de Ror) can. et el. Salzeburg. lic. d. el. et successoribus quod cedente aliquo episcoporum Gurc., Chiem., Seccov. et Lavant. cess. auct. ap. admittere et ex tali cess. singulis eccl. vacantibus de persona idonea providere possint 4. mai. 1466 L 645 52vs."@la .

:Ermahnung a owl:Class ;
    rdfs:label "Ermahnung"@de ;
    :stringInRGX "monitorium"@la,
        "monitorium penale"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Ermahnung ist eine päpstliche Mahnung an den Empfänger, ein beanstandetes Verhalten oder einen rechtswidrigen Zustand zu beenden, zu unterlassen oder zu berichtigen. Im RG ist sie häufig mit einer Narratio über die Umstände der zugrunde liegenden Vergehen verbunden. Vgl. Bearbeitungshinweise, S. 68f."@de ;
    skos:example "RG V 07203: […] monitorium Francisci [Condulmari] camer. ap. ut restituat almarium et certas alias res Jacobino de Rubeis collect. cam. ap. in regno Polonie infra 60 dies sub pena excom. […]"@la,
        "[…] monitorium penale contra Simonem et adherentes ut ab occupatione eccl. Reval. desistant et bona d. eccl. restit. […]"@la .

:Erzbischof a owl:Class ;
    rdfs:label "Erzbischof"@de,
        "archiepiscopus"@la ;
    :stringInRG "aep."@la,
        "aepisc."@la ;
    rdfs:subClassOf :Bischof ;
    skos:definition "Ein Erzbischof ist ein Bischof, der einem Erzbistum vorsteht und zugleich Leitungsrechte innerhalb der zugehörigen Kirchenprovinz ausübt."@de ;
    skos:example "RG IV 00020: Adam Nicolai de Banchcow (Bantkowo) producit m. ratificationis pro oblig. Alberti aep. Gneznen. 3 nov. 1423 OC 3 54r."@la .

:Erzdioezese a owl:Class ;
    rdfs:label "Erzdiözese"@de ;
    rdfs:subClassOf :Dioezese ;
    skos:altLabel "Erzbistum"@de ;
    skos:definition "Eine Erzdiözese ist eine hervorgehobene Diözese, die von einem Erzbischof geleitet wird und in der Regel das Zentrum einer Kirchenprovinz bildet."@de .

:Exekutor a owl:Class ;
    rdfs:label "Exekutor"@de ;
    :stringInRG "exec."@la ;
    rdfs:subClassOf :Funktion ;
    skos:definition "Ein Exekutor ist ein vor Ort eingesetzter Prälat oder kirchlicher Amtsträger, der mit der Durchführung eines päpstlichen Gnadenerweises, insbesondere einer Pfründenprovision, und mit der Durchsetzung der an der Kurie erworbenen Rechtsansprüche eines Petenten in partibus beauftragt wird. Vgl. RG 10, Textband 1/1, S. XVII; Frenz, „Exekutor“, in: LexMA 4, Sp. 160."@de ;
    skos:example "RG V 00026: […] ( exec.: dec. eccl. Cliven. Colon. dioc. ) L 329 17r–18v."@la .

:Exemption a owl:Class ;
    rdfs:label "Exemption"@de ;
    :stringInRG "exempt."@la ;
    :stringInRGX "exemptio"@la,
        "exemtio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Exemtion ist die Herausnahme einer kirchlichen Institution, etwa eines Klosters, oder einer kirchlichen Verwaltungseinheit, etwa einer Diözese, aus der ordentlichen kirchlichen Jurisdiktion und ihre unmittelbare Unterstellung unter den Papst. Streitigkeiten mit der bisher vorgesetzten Einrichtung gehen einer Exemtion häufig voraus. Vgl. Bearbeitungshinweise, S. 58."@de ;
    skos:example "RG IV 00076: Alamania pauperes de Cellis nuncupati: de conf. statutorum et de exemptione quia inquisitio facta p. Fredericum aep. Colon. et Erhardum ep. Wormat. necnon coram Angelo card. Veron. auctoritate concilii Constant. deputato dictos pauperes veros catholicos demonstravit 13 mart. 1426 S 196 281r."@la,
        "RG IV 01919: Conradus el. Magunt. informatur de exemptione ord. b. Marie Theutonicorum a taxatione contra Bohemos […]"@la,
        """cassatio confirmationis exemptionis:

RG II 02500: […] cass. conf. exemtionis d. dom. Wilhelmo de Scoten coll. a iurisdictione dom. hosp. Traiect. a Bartholomeo Carrafa de Neapoli concesse […]"""@la,
        """cassatio exemptionis:

RG III 00382: […] cass. exempt. de iurisdictione ordinaria […]"""@la .

:Exkommunikation a owl:Class ;
    rdfs:label "Exkommunikation"@de ;
    :stringInRG "excom."@la,
        "excom. sent."@la,
        "excommunicatione"@la,
        "excommunicatus"@la,
        "sent. excom."@la ;
    rdfs:subClassOf :Zensurstrafe ;
    skos:definition "\"ursprgl. ein auf Dauer verhängter Ausschluß aus der Kirche (z. T. ohne Möglichkeit der Wiederaufnahme), bedeutete seit der Wende zum 5. Jh. den Entzug kirchl. Rechte, nicht der Kirchengliedschaft selbst, wenngleich zahlreiche Quellen die Wirkung der E. auch weiterhin mit »Ausschluß aus der Kirche« (\"expellere extra Ecclesiam\") oder ähnlichen Wendungen bezeichnen. Eine klare Trennung des Bedeutungsinhalts von E. und →Anathem dürfte schwierig sein; teils wurden beide Begriffe synonym verwendet, teils stand letzterer für die feierl. E., mit der bes. verwerfl. Vergehen geahndet werden sollten. Außer innerkirchl. Folgen (Verbot der Teilnahme an Gottesdienst und Sakramenten, Ausschluß aus der Gemeinschaft der Gläubigen - communio fidelium -, z. T. mit Verkehrsverbot) wurden mit der E. allmählich auch weitreichende Konsequenzen im weltl. Bereich verbunden (Ausschluß von öffentl. Ämtern, Militärdienst u. a. bis zu Exil und Ächtung). Gestützt auf →Gratian, dem für sein Werk schon zahlreiche Quellentexte zur Verfügung standen (vgl. v. a. C.3 q.4), entwickelte die →Dekretistik eine differenzierte E.slehre (z. B. über deren causa iusta bzw. über die ungerechte E.) und unterschied zw. verschiedenen Abstufungen und Wirkungen der E., mitunter in einer verwirrenden Terminologie. In der Folgezeit führten päpstl. Dekretalengesetzgebung und kanonist. Doktrin zu einer weiteren, v. a. auch verfahrensrechtl. Ausgestaltung der Exkommunikation. Von bes. Bedeutung wurde die mit Begehen einer Straftat von selbst (ipso facto, ipso iure) eintretende E. (latae sententiae), ohne daß es einer richterl. Untersuchung bzw. Entscheidung bedurfte. Zu viele mit dieser Art der E. verbundene Tatbestände, zu zahlreiche und zu schnell verhängte E.en (ferendae sententiae) und nicht zuletzt die sog. generelle E. führten zu Mißständen, die ihrerseits die immer deutlichere Wirkungslosigkeit dieser kirchl. Strafe bis hin zur (außer im klerikalen Bereich) völligen Bedeutungslosigkeit zur Folge hatten. →Bann, Abschnitt B.\" (H. Zapp, \"Exkommunikation\", in: LexMA 4, Sp. 170)"@de ;
    skos:example "RG IX 00294: […] ab apostasie reatu et excom. sent. absol. […]"@la .

:Exorzist a :Niedere_Weihegrade,
        owl:NamedIndividual ;
    rdfs:label "Exorzist"@de ;
    skos:definition "Ein Exorzist ist ein Kleriker mit Exorzistat, das sich im Westen aus dem frühchristlichen Dienst der Exorzisten zu einer Durchgangsstufe der ordines minores ohne nennenswerte selbstständige Bedeutung entwickelte. Vgl. Messner, „Exorzistat“, in: LThK 3, Sp. 1129."@de ;
    skos:editorialNote "Kommt im RG m. W. n. nie vor."@de .

:Expektanz a owl:Class ;
    rdfs:label "Expektanz"@de,
        "gratia expectativa"@la ;
    :stringInRG "gr. expect."@la ;
    rdfs:subClassOf :Pfruendenvergabe ;
    skos:definition "Eine Expektanz ist eine rechtsverbindliche päpstliche Anwartschaft (gratia expectativa) auf eine noch nicht vakante Pfründe, durch die der Begünstigte gegenüber anderen Anwärtern bevorzugt wird, selbst gegenüber solchen, die vom zuständigen Bischof begünstigt wurden. Das System päpstlicher Expektanzen entwickelte sich aus dem Reservationsrecht und erweiterte die päpstliche Pfründenvergabe von der Besetzung bereits vakanter Pfründen auf Anwartschaften für noch nicht erledigte Pfründen; diese Praxis ist seit Hadrian IV. (1154–1159) belegt. Vgl. Johannes Mundhenk, „Der Ertrag zweier an den Papst gerichteter Suppliken von 1429/30 für die Geschichte der Externsteiner Kapelle“, in: Westfälische Zeitschrift 126/127, 1976/1977, S. 209. Päpste verliehen besonders zu Beginn ihrer Amtszeit in großem Umfang Anwartschaften auf kirchliche Benefizien. Vgl. RG 10, Textband 1/1, S. XIV."@de ;
    skos:example "RG I 00038: […] de benef. ad coll. abb. etc. mon. s. Galli o. s. Ben. Constant. dioc. […]"@la,
        "RG IV 00016: […] de benef. Leod. dioc. […]"@la,
        "RG VII 00240.: Bernhardus Fabri cler. Spiren. dioc. gr. expect. ut supra c. clausula perinde val. acsi 20 apr. 55 conc. essent 7 mai. 1457 V 447 181v-183r."@la .

:Fabbriche_I a owl:Class ;
    rdfs:label "Fabbriche (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG V"^^xsd:string ;
    :stringInRG "Fabbriche"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale I, Fabbriche"@la ;
    skos:definition """Fabbriche bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Überlieferung beinhaltet beispielsweise Ausgaben für Baumaßnahmen, vornehmlich an römischen Kirchen. Die handschriftlichen Texte sind im Allgemeinen schwer lesbar. (RG V S. LIV f.)"""@de .

:Familienstand_unbekannt a :Familienstand,
        owl:NamedIndividual ;
    rdfs:label "Familienstand_unbekannt"@de ;
    skos:definition "Der Familienstand einer Person ist unbekannt."@de .

:Fastenvorschriften a owl:Class ;
    rdfs:label "Fastenvorschriften"@de ;
    :stringInRG "ieiun."@la ;
    :stringInRGX "carnis esu"@la,
        "lacticiniis vesci"@la,
        "lacticiniorum esu"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"Die Gründe für Suppliken um Dispens vom strengen Fastengebot und Erlaubnis zum Genuss von Milchprodukten (im deutschsprachigen Raum auch \"Butterbriefe\" genannt) sind verschiedener Art, die im Regest i. d. R. nicht eigens aufgeführt werden. Vergleichbar sind die Dispense vom Abstinenzgebot (Verbot des Fleischgenusses). Einzelheiten, an welchen Fastentagen oder -zeiten die Dispens gelten soll, werden nicht berücksichtigt.\" (Bearbeitungshinweise, S. 61f.)"@de ;
    skos:example "RG II 00958: […] disp. sup. carnis esu […]"@la,
        "RG II 01646: […] disp. sup. lacticiniorum esu […]"@la,
        "RG III 00084: […] lic. se cum uxore et liberis super ieiun. disp. faciendi […]"@la,
        "RG VIII 00001: […] m. disp. ut lacticiniis vesci val. […]"@la .

:Ferrajoli_I a owl:Class ;
    rdfs:label "Ferrajoli (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "Cod. Ferrajoli"^^xsd:string,
        "Ferrajoli"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Biblioteca Vaticana, Fondo Ferrajoli"^^xsd:string,
        "Bibliotheca Vaticana, Codices Ferrajoli"^^xsd:string ;
    skos:definition """Ferrajoli bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Ein Konvulut, dass verschiedene Abschriften von Bullen und Breven verschiedener Päpste enthält. (RG VIII S. XXVII)"""@de ;
    skos:editorialNote """Ferrajoli (RG VIII), 
Cod. Ferrajoli (RG IX, RG X)"""^^xsd:string .

:Feststehender_Altar a owl:Class ;
    rdfs:label "Feststehender Altar"@de ;
    :stringInRGX "altare"@la ;
    rdfs:subClassOf :Altar_Objekt ;
    skos:definition "Der feststehende Altar bezeichnet u.a. den geweihten Tisch in einer Kirche, auf dem die Eucharistie gefeiert wird. Er ist Zentrum der Liturgie und oft mit dem Patrozinium verbunden. In großen Kirchen gibt es oft mehrere Altäre (Haupt- und Nebenaltäre)."@de ;
    skos:example "RG V 06590: Martinus Panndorfer domic. Patav. dioc. lic. destruendi altare vetus et erigendi in alio loco in capel. domus sue 11. mai. 1440 L 368 98r."@la .

:Feststellungsurteil a owl:Class ;
    rdfs:label "Feststellungsurteil"@de ;
    :stringInRG "decl."@la ;
    :stringInRGX "declaratio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Ein Feststellungsurteil ist eine schriftliche Entscheidung, die die bestehende Rechtslage in einem konkreten Fall verbindlich feststellt. Im RG betrifft es unterschiedliche Sachverhalte, besonders häufig jedoch die Rechtslage von Pfründen."@de ;
    skos:editorialNote """Bezieht sich auf Objekte:
- Ehe
- Familiarstatus (?)

Andere:
- Geldzahlung
- Kirchliches Amt (?)"""@de ;
    skos:example "RG V 00494: […] de decl. quod Zwederus Hamer de Elten cler. Traiect. dioc. nullum ius in d. can. et preb. habeat […]"@la,
        "RG V 01038: […] de decl. quod prov. d. J. B. facta nulla sit […]"@la,
        "RG V 01267: […] de decl. quod suprad. antelatio etiam ad Cristianum Duytsche cler. Colon. dioc. spectat qui similem gr. antelationis obtin. […]"@la .

:Florenz_II_III_256 a :Bestaende_aus_Florenz,
        owl:NamedIndividual ;
    rdfs:label "Florenz_II._III._256"@de .

:Florenz_II_III_256_I a owl:Class ;
    rdfs:label "Florenz II. III. 256 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG X"^^xsd:string ;
    :stringInRG "Florenz II. III. 256"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Florenz ;
    skos:altLabel "Florenz, Biblioteca Nazionale. Ms."^^xsd:string ;
    skos:definition """Florenz II. III. 256 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band enthält ein Brevenregister der Kurie aus dem Zeitraum von August 1481 bis August 1482. Er wird zu den Armarien zugeordnet und heute in der Nationalbibliothek Florenz aufbewahrt. (RG X S. XLI)"""@de .

:Fondo_Domenicani_I a owl:Class ;
    rdfs:label "Fondo Domenicani (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string ;
    :stringInRG "Fondo Dom."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio segreto Vaticano, Fondo Domenicani"^^xsd:string ;
    skos:definition """Fondo Domenicani bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Bestand enthält vornehmlich Quellen zur Geschichte des Dominikanerordens. (RG VIII S. XXVIII)"""@de .

:Fondo_Veneto_I a owl:Class ;
    rdfs:label "Fondo Veneto (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string ;
    :stringInRG "Fondo Veneto"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio segreto Vaticano, Fondo Veneto"^^xsd:string ;
    skos:definition """Fondo Veneto bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Er beinhaltet Urkunden aus dem Pontifikat Pius’ II. (RG VIII S. XXVIII)"""@de .

:Fondo_dellArchivio_di_Stato_1831_I a owl:Class ;
    rdfs:label "Fondo dell'Archivio di Stato 1831 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string ;
    :stringInRG "ASO"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:definition """Fondo dell'Archivio di Stato 1831 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Er beinhaltet Quittungen, wie beispielsweise Servitienquittungen (unter anderem vom 16. Juli 1413). (RG III S. 8)"""@de .

:Formatari_I a owl:Class ;
    rdfs:label "Formatari (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "F"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Libri Formatarum"^^xsd:string,
        "Formatari (Fondo dell’Archivio di Stato)"^^xsd:string ;
    skos:definition """Formatari bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Sie umfasst Niederschriften über die Erteilung von Weihen an der Kurie. (RG S. XLIV f.)"""@de .

:Franziskanerminoriten a owl:Class ;
    rdfs:label "Franziskanerminoriten"@de ;
    :stringInRG "o. fr. min."@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Franziskanerminoriten sind ein religiöser Orden. \"ein katholischer Bettelorden, der 1209 von Franz von Assisi gegründet wurde.\" (https://database.factgrid.de/wiki/Item:Q164255)"@de .

:Freie_Kuenste a owl:Class ;
    rdfs:label "Freie Künste"@de ;
    :stringInRG "in art."@la,
        "in artibus"@la ;
    rdfs:subClassOf :Studienfach ;
    skos:definition "Die Freien Künste sind das mittelalterliche System der septem artes liberales, das den Lehrstoff und Bildungsgang der höheren Bildung ordnete. Es umfasst in der Regel Grammatik, Rhetorik, Dialektik, Arithmetik, Geometrie, Musik und Astronomie. Vgl. LexMA 1, Sp. 1058–1059."@de ;
    skos:example "RG 4/23: Adam Sloff (de Cassel) bac. in art. cler. Magunt. de conf. par. eccl. in villa Frommershusen Magunt. dioc. vac. p. o. Johannis Sloff olim lite pend. inter d. Adam et Henricum Monch cler. d. dioc. 26 nov. 1417 S 107 56r."@de .

:Friedhof a owl:Class ;
    rdfs:label "Friedhof"@de ;
    :stringInRG "cimit."@la ;
    :stringInRGX "cimiterium"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Ein christlicher Friedhof ist ein geweihter Ort, der der Bestattung von Christen und dem liturgisch geprägten Totengedenken unter kirchlicher Aufsicht dient."@de ;
    skos:example "RG VI 03676: […] de transl. cimit. ad capel. s. Johannis, que reparetur […]"@la .

:Friedhofskapelle a owl:Class ;
    rdfs:label "Friedhofskapelle"@de ;
    :stringInRG "capel. cimit."@la ;
    :stringInRGX "capella s. Wolffgangi in cripta in cimiterio"@la ;
    rdfs:subClassOf :Kapelle ;
    skos:definition "Eine Kapelle, die sich auf einem Friedhof befindet."@de ;
    skos:example "RG IV 01311: Kaltarn capella s. Wolffgangi in cripta in cimiterio par. eccl. s. Marie Trident. dioc. : de indulg. 21 mart. 1428 S 224 78r, L 279 282v."@la .

:Fruehmesser a owl:Class ;
    rdfs:label "Frühmesser"@de ;
    :stringInRGX "premissarius"@la,
        "primissarius"@la ;
    rdfs:subClassOf :Pfarrkirchenamt ;
    skos:definition "Ein Frühmesser ist ein Geistlicher, der an einer Kirche für die Feier der morgendlichen Frühmesse zuständig ist."@de ;
    skos:editorialNote "Im RG können auch Personen als Frühmesser bezeichnet werden, die noch nicht die Priesterweihe erhalten haben. Der Begriff ist daher nicht zwingend als Nachweis der tatsächlichen Messzelebration zu verstehen."@de ;
    skos:example "RG IV 00013: Adam Fleszer primissarius in Kuinspach Spiren. dioc. recip. subdiacon. in curia 23 febr. 1426 F 1 16r."@la .

:Fuerstentum a owl:Class ;
    rdfs:label "Fürstentum"@de ;
    :stringInRGX "princeps"@la ;
    rdfs:subClassOf :Ort ;
    skos:definition "Ein Fürstentum ist ein weltliches Herrschaftsgebiet, das einem Fürsten zugeordnet ist."@de ;
    skos:example "RG VIII 05977: Wratislav. Univers. civit. W. civ., proconsules et civit. W.: de conf. privil. Caroli IV. R. I. et Bohemie regis p. Sigismundum R. I. conf. quod nullus princeps , bar. , nob. , mil. , civ. aut al. persona ad actoris cuiusquam instantiam extra regnum Bohemie et regalis curie iudicium citari val. 24. sept. 1463 S 570 93rss."@la .

:Gebaeudeabriss a owl:Class ;
    rdfs:label "Gebäudeabriss"@de ;
    :stringInRGX "demoliendi"@la,
        "demolire"@la,
        "demolitione"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Ein Gebäudeabriss ist die gezielte, genehmigungspflichtige Entfernung eines bestehenden Bauwerks, bei der dessen bauliche Substanz ganz oder überwiegend beseitigt wird."@de ;
    skos:example "RG VI 03676: Johannes mag. dom. hosp. b. Marie Theotonicorum Jeroslomitani p. Livoniam de demolitione murorum capel. s. Andree non longe a castro Rigen. d. ord. distante ac de transl. cimit. ad capel. s. Johannis, que reparetur 17. aug. 1452 S 461 293r, L 479 104vs."@la,
        "RG VI 05089: […] de lic. demoliendi capel. […] de ligno exstructa necnon reconstruendi ex lapidibus […]"@la .

:Geleitbrief a owl:Class ;
    rdfs:label "Geleitbrief"@de ;
    :stringInRG "litt. passus"@la,
        "salv. cond."@la ;
    :stringInRGX "littera passus"@la,
        "salvus conductus"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Ein Geleitbrief ist ein Schutzbrief für eine Reise, der einer Person sicheres Geleit oder Durchreise gewährt."@de ;
    skos:example "RG II 08872: Gerlacus Florentii fam. et littera passus 13 mai. 1409 V 337 85."@la,
        "RG V 00353: Andreas filius magnifici mil. dom. Czeschkovis de Iambiniza (Dambnizc) nob. vir, cler. Gneznen. dioc., fam. Francisci [Condulmari] card. et camerarii pape salvus conductus c. 3 fam. 5. iul. 1435 DC 19 105v."@la,
        "RG VI 00060: Albertinus Boqueti et Theodericus Frudichem (Frundeke) cursores et fam. pape litt. passus ad partes Italie 13. ian. 1450 V 410 287v."@la .

:Geluebde a owl:Class ;
    rdfs:label "Gelübde"@de ;
    :stringInRGX "votum"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Ein Gelübde ist ein freiwilliges, öffentlich oder privat abgelegtes religiöses Versprechen, durch das sich eine Person gegenüber Gott zu einer bestimmten Handlung oder Lebensweise verpflichtet."@de ;
    skos:example "RG V 00020: […] de decl. sup. voto peregrinationis ad terram sanctam […]"@la .

:Generalvikar a owl:Class ;
    rdfs:label "Generalvikar"@de ;
    :stringInRG "vic. gen."@la ;
    :stringInRGX "vic. generalis"@la,
        "vicarius generalis"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Generalvikar ist ein dem Bischof beigeordneter und von ihm abhängiger stellvertretender Amtsträger, der seit dem 12. Jahrhundert bischöfliche Leitungs- und Jurisdiktionsaufgaben wahrnahm. Seine Kompetenz und Amtsbezeichnung variierten örtlich und zeitlich; belegt sind unter anderem procurator, vicesgerens, vicarius episcopi in spiritualibus, vicarius generalis et/vel officialis sowie seit dem 14. Jahrhundert nördlich der Alpen vicarius in spiritualibus generalis ecclesiae et officialis curiae. Die Ausbildung des Amtes hängt mit der Zunahme bischöflicher Amtsgeschäfte, der häufigen Abwesenheit von Bischöfen, dem Bedarf an juristisch qualifizierter geistlicher Gerichtsbarkeit und der Zurückdrängung der Archidiakone zusammen; wo Generalvikar und Offizial getrennt waren, wurden ihre Zuständigkeiten eigens abgegrenzt. Vgl. Paarhammer, „Generalvikar“, in: LexMA 4, Sp. 1223."@de ;
    skos:example "RG IV 00871: Basilea ep. et eius vic. gen.: m. absol. laicum Lingon. dioc. qui aep. Strigonien. venientem ad concilium Constant. spoliaverat 31 ian. 1418 V 352 34v."@la .

:Gewaltdelikte a owl:Class ;
    rdfs:label "Gewaltdelikte"@de ;
    :stringInRGX "homicidium"@la,
        "hostiliter ingredi"@la,
        "hostiliter intrare"@la,
        "hostiliter invadere"@la,
        "interficere"@la,
        "manus iniecere"@la,
        "percussio"@la,
        "percutere"@la,
        "vulnerare"@la,
        "vulneratio"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Überbegriff für Tötungsdelikte, Körperverletzung, Raub, Geiselnahme etc."@la ;
    skos:example "RG III 00159: […] m. absol. quosdam comites et complices cler. Salzeburg. dioc., qui patr. Antiochen., ep. Misnen. et quendam baronem Prag. dioc. oratores Wenceslai Rom. regis de concilio Pisan. revertentes captiverunt […]"@la,
        "RG III 01827: […] m. absol., quia fratrem suum interfecit […]"@la,
        "RG IV 00198: […] de absol. et habil. quia ipse laicus torture cuiusdam iudei verbis (si ille iudeus ultra torqueretur ipse bene diceret ubi pecunia sua iacet) consensum et favorem prebuit d. iudeo post paucos dies expirato et quia ep. pro collatione ord. pecuniam dederat […]"@la,
        "RG IV 00871: […] m. absol. laicum Lingon. dioc. qui aep. Strigonien. venientem ad concilium Constant. spoliaverat […]"@la,
        "RG IV 00903:[…] de absol. quod hostiliter ingressi sunt in terram Wallesie cuius incole concivem Gieschardum molestaverant […]"@la,
        "RG IX 04409: Martinus Li(e)chtenberg scol. Argent. dioc. referens quod in pubertate constit. iocando lapides proiecit et quod quidam lapide percussus fuit ut decesserit portata fuit ad cam. bulla sup. abol. ab homicidio (in margine: restit. ) 23. febr. 1470 T 11 109r."@la,
        """RG X 5581: [...] de perp. beneficiis in eccl. Reval. et in eccl. Osil. (insimul 5 m. arg.) vacat. p. priv. Pauli Bour- garde quia unac. nonnullis complicibus in quadam taberna ab Urbe n. multum distante quasi temp. noctis personaliter interfuit ubi tunc homicidium necnon plurime letales vulnerationes commissi fuerunt in quib. auxilium prestitit, Committ. in Rota
13. febr. 81 S 802 94rs [...]"""@la .

:Gewohnheit a owl:Class ;
    rdfs:label "Gewohnheit"@de ;
    :stringInRGX "consuetudo"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Consuetudo (Gewohnheit) bezeichnet eine durch wiederholte Praxis entstandene und allgemein anerkannte Regel oder Übung, die innerhalb einer Gemeinschaft normative Wirkung entfalten kann, insbesondere im rechtlichen und sozialen Kontext."@de ;
    skos:example "RG II 01005: […] m. cass. consuetudinem de consensu minoris partis […]"@la,
        "RG IV 14185: […] de abolitione consuetudinis quod delinquentes sepulturam eccl. n. recipiant […]"@la .

:Gnadenerweiterung a owl:Class ;
    rdfs:label "Gnadenerweiterung"@de ;
    :stringInRG "exten."@la,
        "extensio"@la ;
    :stringInRGX "amplificatio"@la ;
    rdfs:subClassOf :Nachbesserung ;
    skos:definition "Eine Gnadenerweiterung ist die nachträgliche Ausweitung des Geltungsbereichs einer bereits gewährten Gnade."@de ;
    skos:example "RG II 05831: […] exten. gr. de benef. vacat. in prov. Magdeburg. seu Bremen. cass. quoad Brandenburg. Havelberg. et Razeburg. dioc. […]"@la,
        "RG IX 02888: […] amplificatio dispensationis […]"@la,
        "RG VI 04591: […] amplificatio off. collect. ad magnum ducatum Liptwanie et prov. Leopolien. […]"@la .

:Griechischer_Kaiser a owl:Class ;
    rdfs:label "Griechischer Kaiser"@de ;
    :stringInRG "imper. Grecorum"@la ;
    rdfs:subClassOf :Kaiser ;
    skos:definition "Der griechische Kaiser ist der byzantinische Kaiser als Herrscher des Oströmischen Reiches, der in der Tradition des römischen Imperiums stand und im westlichen Sprachgebrauch von dem römisch-deutschen Kaiser unterschieden wurde."@de ;
    skos:example "RG V 00156: […] fit mentio in litt. ad imper. Grecorum [= Epp. pont. ad concil. Florentin. II, 217, p. 113ss] […]"@la .

:Guardian a owl:Class ;
    rdfs:label "Guardian"@de ;
    :stringInRG "guard."@la ;
    :stringInRGX "guardianus"@la ;
    rdfs:subClassOf :Klosteramt_Leitung ;
    skos:definition "Ein Guardian ist der Hausobere einer Ordensgemeinschaft, die der Minderbrüderregel folgt; die Bezeichnung ist nur für diese Gemeinschaften bekannt und geht auf Franziskus von Assisi zurück. Vgl. Frank, „Guardian(us)“, in: LThK 4, Sp. 1087."@de ;
    skos:example "RG VI 01583: Glacen. guard. et fr. dom. s. Francisci op. o. fr. min. Prag. dioc. : supplic. habitatoribus d. op. de reconciliatione capel. corp. Christi in suburbio d. op. p. Hussitas destructe 5. apr. 1452 S 458 60v, V 424 39rs."@la .

:Gueter a owl:Class ;
    rdfs:label "Güter"@de ;
    :stringInRGX "bona"@la,
        "bona et mobilia"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Güter bezeichnen Vermögenswerte, bewegliches und bewegliches Gut, das einer Person oder Institution rechtlich zugeordnet ist."@de ;
    skos:example "RG I 01670: Johannes ep. Basil. S 50 142v A 226 166 v 233 133 - pugil et strenuus defensor eccl. conceduntur eius bona et mobilia tempore obitus Johanni tit. ss. IV Cor. card. 26 iun. 1385 V 296 186v 300 485."@la .

:Gueterentfremdung a owl:Class ;
    rdfs:label "Güterentfremdung"@de,
        "alienatio bonorum"@la ;
    :stringInRGX "alienationes bonorum"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Güterentfremdung bezeichnet die unrechtmäßige oder nicht bestimmungsgemäße Veräußerung oder Zweckentfremdung von (kirchlichen) Gütern."@de ;
    skos:example "RG III 01638: […] cass. alienationes bonorum mense aepisc. per predecessors eius factis […]"@la,
        "RG VII 01266: Johannes de Baden de marchionum gen. sed. ap. not., litig. contra Vulpertum de Derß, Ludovicum de Helmstat, Reinhardum de Helmstat, Johannem de Lisura, Ludovicum de Ast et Job Venner al. de Ried iurat p. germanum ne bona eccl. Trever. alienet 5 nov. 1456 OS 76 147v, OC 8 45r."@la .

:Haendler a owl:Class ;
    rdfs:label "Händler"@de ;
    :stringInRG "merc."@la,
        "mercator"@la ;
    rdfs:subClassOf :Beruf ;
    skos:definition "Ein Händler ist eine Person, die gewerbsmäßig mit Waren handelt und durch Kauf, Verkauf oder Vermittlung wirtschaftliche Geschäfte betreibt."@de ;
    skos:example "RG 3/324: Bartholomeus Bartholomei de Spinis civ. et mercator Florentin. fam. nuntius ad Francie Alamanie Italie partes destin salc. cond. 20 febr. 1415 V 346 281."@de .

:Herstellung_der_Rechtsfaehigkeit a owl:Class ;
    rdfs:label "Herstellung der Rechtsfähigkeit"@de ;
    :stringInRG "habil."@la,
        "rehab."@la,
        "rehabil."@la ;
    :stringInRGX "habilitatio"@la,
        "rehabilitatio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Die Herstellung der Rechtsfähigkeit ist die Gewährung oder Wiederherstellung der habilitas, durch die eine Person trotz eines bestehenden oder früheren rechtlichen Hindernisses wieder zur Ausübung klerikaler Funktionen oder zur Erlangung eines Amtes befähigt wird. Vgl. Bearbeitungshinweise, S. 60f."@de ;
    skos:example "RG I 00096: […] abolitio infamie et habilitatio […]"@la .

:Herzensmilde_Mangel a owl:Class ;
    rdfs:label "Herzensmilde Mangel"@de,
        "defectus lenitatis"@la ;
    :stringInRG "def. len."@la,
        "def. lenitatis"@la ;
    rdfs:subClassOf :Mangel ;
    skos:definition "Defectus lenitatis bezeichnet im kanonischen Recht einen rechtlichen Makel, der aus der Beteiligung an Gewalthandlungen oder Blutvergießen (insbesondere Tötung oder schwere Körperverletzung) resultiert und der die Ausübung bestimmter geistlicher Ämter oder Weihen hindert."@de ;
    skos:example "RG II 00411: […] disp. sup. def. len. […]"@la .

:Herzog_von_Bayern a owl:Class ;
    rdfs:label "Herzog von Bayern"@de ;
    :stringInRGX "Bavarie dux"@la ;
    rdfs:subClassOf :Herzog ;
    skos:definition "Ein Herzog von Bayern ist ein Herzog, dessen Herrschaftstitel auf das Herzogtum Bayern bezogen ist."@de ;
    skos:example "RG II 06693: Rupertus Bavarie dux et com. Palatinus et Elizabeth eius ux. Romanorum rex: m. ( August. Wormat. Herbip. Verden. ep. ), ut exigant decimam in Alamania Brabantia Flandria in subsidium d. regis qui quam celerrime Romam accessurus sit 1 oct. 1403 V 320 183v."@la .

:Herzog_von_Braunschweig a owl:Class ;
    rdfs:label "Herzog von Braunschweig"@de ;
    :stringInRGX "dux Brunswicen."@la ;
    rdfs:subClassOf :Herzog ;
    skos:definition "Ein Herzog von Braunschweig ist ein Herzog, dessen Herrschaftstitel auf das Herzogtum Braunschweig bezogen ist."@de ;
    skos:example "RG I 00040: Albertus natus Magni ducis Brunswicen. ( cler. ) Zwerin. dioc. v. Balthasar dux Brunswicen."@la .

:Herzog_von_Burgund a owl:Class ;
    rdfs:label "Herzog von Burgund"@de ;
    :stringInRGX "dux Burgundie"@la ;
    rdfs:subClassOf :Herzog ;
    skos:definition "Ein Herzog von Burgund ist ein Herzog, dessen Herrschaftstitel auf das Herzogtum Burgund bezogen ist."@de ;
    skos:example "RG I 03179: Philippus dux Burgundie v. Guillermus de, Hannonia."@la .

:Herzog_von_Lothringen a owl:Class ;
    rdfs:label "Herzog von Lothringen"@de ;
    :stringInRGX "Lotharingie dux"@la,
        "dux Lotharingie"@la ;
    rdfs:subClassOf :Herzog ;
    skos:definition "Ein Herzog von Lothringen ist ein Herzog, dessen Herrschaftstitel auf das Herzogtum Lothringen bezogen ist."@de ;
    skos:example "RG I 00332: Karolus dux Lotharingie S 75 21 216."@la .

:Herzog_von_Oesterreich a owl:Class ;
    rdfs:label "Herzog von Österreich"@de ;
    :stringInRGX "dux Austrie"@la ;
    rdfs:subClassOf :Herzog ;
    skos:definition "Ein Herzog von Österreich ist ein Herzog, dessen Herrschaftstitel auf das Herzogtum Österreich bezogen ist."@de ;
    skos:example "RG V 00156: Albertus R.R. Albertus (dux Austrie et marchio Moravie) [deinde Romanorum rex] dux Austrie et marchio Moravie et nob. mul. Elizabeth ux. fit mentio in litt. ad imper. Grecorum [= Epp. pont. ad concil. Florentin. II, 217, p. 113ss] 23. sept. 1439 V 366 357rss."@la .

:Herzog_von_Pommern a owl:Class ;
    rdfs:label "Herzog von Pommern"@de ;
    :stringInRGX "Pomeranie dux"@la ;
    rdfs:subClassOf :Herzog ;
    skos:definition "Ein Herzog von Pommern ist ein Herzog, dessen Herrschaftstitel auf das Herzogtum Pommern bezogen ist."@de ;
    skos:example "RG IV 02770: Ericus rex Dacie etc. (et Pomeranie dux) de lic. fundandi studium generale 26 ian. 1419 S 120 254."@la .

:Herzog_von_Sachsen a owl:Class ;
    rdfs:label "Herzog von Sachsen"@de ;
    :stringInRGX "dux Saxonie"@la ;
    rdfs:subClassOf :Herzog ;
    skos:definition "Ein Herzog von Sachsen ist ein Herzog, dessen Herrschaftstitel auf das Herzogtum Sachsen bezogen ist."@de ;
    skos:example "RG IX 00109: Albertus dux Saxonie et Anna ux. alt. port. 5. mart. 1468 L 664 199r."@la .

:Herzog_von_Schlesien a owl:Class ;
    rdfs:label "Herzog von Schlesien"@de ;
    :stringInRGX "dux Slesie"@la ;
    rdfs:subClassOf :Herzog ;
    skos:definition "Ein Herzog von Schlesien ist ein Herzog, dessen Herrschaftstitel auf das Herzogtum Schlesien bezogen ist."@de ;
    skos:example "RG IX 00233: Andreas Scoda in civit. et dioc. Wratislav. cam. ap. collect. qui prepos. eccl. s. Crucis Oppulen. Wratislav. dioc. in manibus Pii II. resign. et Nicolaus Kiczka cler. d. dioc. mag. in art. cui de d. prepos. p. Pium II. prov. fuit can. eccl. Wratislav. rect. alt. sub titulo Assumptionis b. Marie virg. in par. eccl. in Othmont Wratislav. dioc. et heredes Johannis Schilhan inter al. referentes quod quond. Conradus ep. Wratislav. de anno 1425 d. alt. erexit quodque quond. Bernhardus dux Slesie patron. d. par. eccl. de anno 1442 ius patron. d. quond. nob. viro Johanni Schilhan donavit: de conf. 26. nov. 1464 S 577 34r."@la .

:Herzog_von_Schleswig a owl:Class ;
    rdfs:label "Herzog von Schleswig"@de ;
    :stringInRGX "dux Sleswic."@la ;
    rdfs:subClassOf :Herzog ;
    skos:definition "Ein Herzog von Schleswig ist ein Herzog, dessen Herrschaftstitel auf das Herzogtum Schleswig bezogen ist."@de ;
    skos:example "RG IV 00050: Adolphus dux Sleswic. alt. port. 23 mart. 1420 L 237 248r."@la .

:Herzogtum a owl:Class ;
    rdfs:label "Herzogtum"@de ;
    :stringInRGX "ducatus"@la ;
    rdfs:subClassOf :Ort ;
    skos:definition "in Herzogtum ist der Amts- und Herrschaftsbereich eines Herzogs und bezeichnet meist ein größeres Territorium, das oft Teil eines Königreichs ist."@de ;
    skos:example "RG V 00031: quond. Adolphus [de Marka] ep. Leod. et capit. eccl. Leod., confirmantes arbitrium inter certas progenies civit. Leod., comitatus Lossen. et ducatus de Bulloren conf. p. Carolum IV. et Sigismundum R.I. et ultimo p. Fredericum R.R., deputatis desup. exec. p. Martinum V. fit mentio 30. sept. 1444 S 399 299vss."@la .

:Hochmeister_des_Deutschen_Ritterorden a owl:Class ;
    rdfs:label "Hochmeister des Deutschen Ritterorden"@de,
        "magister generalis"@la ;
    :stringInRG "mag. gen."@la ;
    rdfs:subClassOf :Klosteramt_Leitung ;
    skos:definition "Der Hochmeister des Deutschen Ritterordens ist der auf Lebenszeit gewählte oberste Leiter des Deutschen Ritterordens, dem die zentralen Ordensämter Großkomtur, oberster Marschall, Tressler, Trappier und Spittler assistieren. Vgl. Boockmann, „Deutscher Ritterorden“, in: LexMA 3, Sp. 768–777."@de ;
    skos:example "RG IV 01578: Colonia civitas mag. gen. et fr. o. P. : de indulg. pro capitulo generali Colonie celebrando; de lic. quod mag. gen. in capitulo generali Colonie celebrando valeat doctorare duos fratres abiles ut gradum suscipiant doctoralem 11 apr. 1419 S 124 21r, lic. doctorandi L 203 202r."@la,
        "RG IV 02822: Fernandus ep. Lucen. constit. nuntius ad locum ubi conventio inter Sigismundum regem et Wladislaum Polonie regem et Alexandrum Litwanie ducem ad procurandam concordiam inter prefatos et mag. gen. et fratres hosp. b. Marie Theuton. 18 febr. 1423 V 354 186v."@la .

:Hospital a owl:Class ;
    rdfs:label "Hospital"@de ;
    :stringInRG "dom. hosp."@la,
        "hosp."@la,
        "hosp. paup."@la ;
    :stringInRGX "domus hosp."@la ;
    rdfs:subClassOf :Institution ;
    skos:altLabel "Spital"@de ;
    skos:definition "Ein Hospital ist eine kirchliche, städtische oder ordensförmig organisierte Fürsorgeinstitution, die im Mittelalter vor allem der Aufnahme und Versorgung von Armen, Alten, Pilgern und anderen hilfsbedürftigen Personen diente. Die Versorgung Kranker konnte zu seinen Aufgaben gehören, bildete aber nicht notwendig seine primäre Funktion. Es verband karitative, religiöse, wirtschaftliche und administrative Funktionen. Vgl. U. Lindgren, „Hospital“, in: LexMA 5, Sp. 134–137."@de ;
    skos:example "RG III 00292: Arnoldus de Doenen fr. hosp. s. Johannis Jerosol. Traiect. presb. disp. retin. l vel 2 benef. compat. cum precept. dicte dom. hosp. 4 ian. 13 L 166 138, lect. 23 mart. 1413 R 329 120."@la .

:IE_III_I a owl:Class ;
    rdfs:label "IE III (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string ;
    :stringInRG "IE III"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Florenz ;
    skos:altLabel "Florenz, Bibl. nazionale XIX 79"^^xsd:string ;
    skos:definition """IE III bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band umfasst vom Thesaurarienotar (Notar der Schatzmeisterei) zusammengestellten Abrechnungen aus der Zeit 1411 bis 1413. (RG III S. 9)"""@de .

:IE_II_I a owl:Class ;
    rdfs:label "IE II (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string ;
    :stringInRG "IE II"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Florenz ;
    skos:altLabel "Florenz, Bibl. nazianale XIX 81"^^xsd:string ;
    skos:definition """IE II bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band stammt aus der Thesaurarie (die päpstliche Schatzmeisterei) und enthält als Teil der Reihe Introitus et Exitus das Hauptrechnungsbuch über die Einnahmen und Ausgaben der Apostolischen Kammer. (RG III S. 8)"""@de .

:IE_I_I a owl:Class ;
    rdfs:label "IE I (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string ;
    :stringInRG "IE I"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Florenz ;
    skos:altLabel "Florenz, Bibl. nazionale XIX 80"^^xsd:string ;
    skos:definition """IE I bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band stammt aus der Thesaurarie (die päpstliche Schatzmeisterei) und enthält als Teil der Reihe Introitus et Exitus das Hauptrechnungsbuch über die Einnahmen und Ausgaben der Apostolischen Kammer. (RG III S. 8)"""@de .

:Ind_323_I a owl:Class ;
    rdfs:label "Ind. 323 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string ;
    :stringInRG "Ind. 323"^^xsd:string ;
    rdfs:subClassOf :Kuriale_Ueberlieferungseinheit ;
    skos:definition "Ind. 323 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist."@de ;
    skos:editorialNote "Weitere Informationen hierzu fehlen bislang, da die betreffende Abkürzung im RG III weder in der Einleitung noch im Siglenverzeichnis erläutert wird. Da sie dort jedoch mehrfach Verwendung findet, kann ein Schreibfehler ausgeschlossen werden. Höchstwahrscheinlich handelt es sich dabei um einen Index. Es lässt sich ausschließen, dass andere bekannte Registerreihen wie Introitus et Exitus oder Indici gemeint sind, da für diese im RG III bereits andere Abkürzungen verwendet werden."@de .

:Index_Cedularum_Consistorialium_I a owl:Class ;
    rdfs:label "Index Cedularum Consistorialium (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string ;
    :stringInRG "Ind. Ced."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio segreto Vaticano, Index Cedularum Consistorialium"^^xsd:string ;
    skos:definition """Index Cedularum Consistorialium bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist.

Dieser in der Barockzeit entstandene Band enthält eine Zusammenstellung von Konsistorialpfründen und deren Servitien für die Pontifikate von Martin V. bis Clemens VIII. Er ist alphabetisch nach Diözesen geordnet; als Quellen dienten vor allem Annaten-, Obligations- und Kommunregister. Der Zweck der Anlage war vermutlich die Überprüfung der Servitientaxen. Die Einträge sind besonders in jenen Fällen von Bedeutung, in denen die zugrunde liegenden Register verloren gegangen sind. (RG VIII S. XXXII)"""@de .

:Indice_I a owl:Class ;
    rdfs:label "Indice (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "I"^^xsd:string,
        "Indice"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Indici"^^xsd:string ;
    skos:definition """Indice bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Es handelt sich um die hand- bzw. maschinenschriftlichen Findbücher und Karteien des Vatikanischen Archivs. (RG V S. LXII)

Im Vergleich zu anderen Beständen weist diese Serie die geringsten Überlieferungsverluste auf. (Hermann Diener 1971 S. 315)"""@de ;
    skos:editorialNote """Indice (RG V);
I (RG III, RG IV, RG VII, RG VIII, RG IX, RG X)"""^^xsd:string .

:Indult a owl:Class ;
    rdfs:label "Indult"@de ;
    :stringInRG "indult."@la ;
    :stringInRGX "indultum"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Ein Indult ist ein päpstlicher Gnadenerweis oder eine besondere Vergünstigung, die im Einzelfall gewährt wird. Im RG ist indultum – wie gratia und declaratio – ein weit gefasster Begriff für unterschiedliche Gnadenerweise. Vgl. Bearbeitungshinweise, S. 57."@de ;
    skos:editorialNote """Bezieht sich auf Objekt:
- Beichtvater"""@de ;
    skos:example "RG I 00029: Albertus ep. Tarbat. S 50 105 (petit div. indulta eligendi confessorem, providendi 2 personis de can. sub expect. preb. etc. privandi adher. Barth. beneficiis eaque aliis conferendi) 50 108 170v 61 6v. I 361122 149v. prov. 24 ian. 1379 A 219 424."@la .

:Infamie a owl:Class ;
    rdfs:label "Infamie"@de ;
    :stringInRGX "infamia"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition """"erstmals 419 in das sich bildende kirchl. Recht übernommen, das allen von der I. Behafteten die Klage- und Zeugnisfähigkeit nimmt. Wichtig für das kirchl. Prozeßrecht wurden die →pseudoisidor. Dekretalen, die auch durch die weite Rezeption des röm. I. begriffs jegl. Absetzung kirchl. Amtsträger unterbinden wollten. →Gratian übernahm diese Bestimmungen und bot zugleich Ansätze zu der später voll ausgebauten Unterscheidung zw. einer infamia facti als tatsächl. Verlust des guten Rufes und der infamia iuris als hoheitl. ausgesprochener I. als oder infolge einer Strafe. Die I. wurde auf viele Vergehen (bes. gegen den Glauben und die Einheit der Kirche, gegen die Religion, die kirchl. Hierarchie, das Leben, die guten Sitten und das →Eigentum) ausgedehnt, auf →Fälschungen, →Calumnia und allg. auf jede schwere Sünde. Die hauptsächl. Rechtswirkungen waren: Unfähigkeit zur Anklage, zum Zeugnisgeben und zum Weiheempfang. Da die I. grundsätzl. von Dauer war, gab es die Möglichkeit der Aufhebung in Einzelfällen, wobei in der Regel nicht nach dem Entstehungsgrund im weltl. oder kirchl. Recht unterschieden wurde, sondern der Papst für das kirchl. und der Ks. für das weltl. Recht die restitutio in integrum gewähren konnten. Zur Verteidigung gegen selber erlittenes Unrecht und für die Verfolgung der crimina excepta (→Häresie, →Majestätsverbrechen und →Simonie) fielen die rechtl. Beschränkungen der Infamen (fast) alle weg." (R. Weigand, "Infamie", in: LexMA 5, Sp. 412).

abolitio (auch absolutio) macule infamie: "Aufhebung des Makels des üblen Rufes, der mit der Würde des Priesteramts unvereinbar ist" (RG Bearbeitungshinweise, S. 52)."""@de ;
    skos:example "RG III 01455: […] abol. infamie macule ex pluralitate benef. et disp. retin. 2 benef. ad vitam […]"@la,
        "RG IV 01258: Burkardus Bill subdiac. Constant. absol. ab infamia quod sororem suam Annam Billin carnaliter cognoverit etc. 13 oct. 1422 L 220 145r."@la .

:Inhabilitaet a owl:Class ;
    rdfs:label "Inhabilität"@de ;
    :stringInRG "inhabil."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition """"Unfähigkeit (zur Ausübung klerikaler Funktionen)" (RG-Bearbeitungshinweise, S. 26).

"inhabilitas ergibt sich beim Empfang von Weihen" (RG Bearbeitungshinweise, S. 52).

kein Eintrag im LexMA und bei Sägmüller"""@de ;
    skos:example "RG II 02005: […] disp. sup. inhabil. causa (obtinebat eas post revoc. dispensationum) […]"@la,
        "RG III 00271: […] abol. inhabil. […]"@la,
        "RG III 00502: Conradus Luffer abol. inhabil., quia […]"@la .

:Instandhaltung_Gebaeude a owl:Class ;
    rdfs:label "Instandhaltung Gebäude"@de ;
    :stringInRGX "conservationem"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "z.B. als Objekt für einen Indulgenzbrief. Achtung: Nicht zu verwechseln mit dem Schutzbrief (littera conservatoria)."@de ;
    skos:example "RG V 07376: Obernperg (Obernpurg) Patav. dioc. capel. Corporis Christi op. O.: de indulg. pro conservatione 6. apr. 1446 S 410 267rs, L 430 293vs."@la,
        """RG X 1184:
Cella Vetus
Abba. et monial. mon. Celle Veteris o. Cist. Magunt. dioc. inter al. referentes quod propter conservationem d. mon. et illius possessionum 400 fl. renen. certis personis solv. debent et quod 3 perp. s. c. benef. altaria nunc. in supremo alt. eccl. d. mon. ad coll. d. mon. pertin. p. personas in d. mon. degentes ab eodem mon. alienata fuerunt: de incorp. d. monasterio d. 3 benef. altaria nunc. (insimul 9 m. arg.) 9. decb. 78 S 775 252rs, L 788 115vs [...]"""@la .

:Instrumenta_Miscellanea_I a owl:Class ;
    rdfs:label "Instrumenta Miscellanea (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "IM"^^xsd:string,
        "Instr. Misc."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Arch. Vat. Instrum. Miscellanea 336"^^xsd:string,
        "Archivio Segreto Vaticano, Instrumenta Miscellanea"^^xsd:string ;
    skos:definition """Instrumenta Miscellanea bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Es handelt sich um eine Sammlung von Einzelblättern und Faszikeln unterschiedlichster Art und Herkunft. (RG X S. XLIX)"""@de ;
    skos:editorialNote "IM (RG II, RG IV, RG V), Instr. Misc. (RG IX, RG X)"^^xsd:string,
        "Im RG X steht dazu: \"Es handelt sich um Einzelstücke mit den Nummern Instr. Misc. 3921, Instr. Misc. 5409 und Instr. Misc. 7305.\" Diese Angabe stimmen auch mit den entsprechenden Nummern."^^xsd:string .

:Interdikt a owl:Class ;
    rdfs:label "Interdikt"@de ;
    :stringInRG "interd."@la,
        "interdictum"@la ;
    rdfs:subClassOf :Zensurstrafe ;
    skos:definition "Ein Interdikt ist eine kirchliche Zensurstrafe, durch die für eine Person, eine Gemeinschaft oder ein Gebiet die Feier bestimmter Sakramente und kirchlicher Handlungen ganz oder teilweise untersagt wird."@de ;
    skos:example "RG I 00485: […] lic. celebrari faciendi in locis interdictis […]"@la,
        "RG I 00667: […] ( cass. ) de lic. celebrari faciendi tempore interdicti […]"@la,
        "RG I 03241: […] lic. audiendi tempore interdicti divina […]"@la,
        "RG II 02492: […] et cass. interd. latum a Gelasio abb. mon. s. Jacobi Schotorum Erfford. o. s. Ben. Magunt. dioc. […]"@la,
        "RG III 00165: […] de locis interdictis […]"@la .

:Introitus_et_Exitus_I a owl:Class ;
    rdfs:label "Introitus et Exitus (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG I"^^xsd:string,
        "RG III"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "I"^^xsd:string,
        "IE"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Introitus et Exitus"@la,
        "Introitus et Exitus"@la ;
    skos:definition """Introitus et Exitus bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Dabei handelt es sich um die Hauptbücher der zentralen kurialen Finanzverwaltung. Die Serie dient oft als Hilfe zur Erschließung verlorengegangener Annatenregister. Im „Introitus“-Teil wurde der Eingang der Annatengelder unter Nennung von Pfründe, Inhaber und Diözese registriert, während der „Exitus“-Teil den Ausgang der Gelder dokumentiert. (Fink 1943 S. 43)"""@de ;
    skos:editorialNote """I (RG I); 
IE (RG III) + 
I = Cod. Bibl. Nat . Florent. XIX nr. 80
II = Cod. Bibl. Nat. Florent. XIX nr. 81
III = Cod. Bibl. Nat. Florent. XIX nr. 79;
IE (RG IV, V, VI, VII, VIII, IX, X)

In RG III einmal als "JE" und in RG IV über 200 "JE\""""^^xsd:string .

:Inzest a owl:Class ;
    rdfs:label "Inzest"@de ;
    :stringInRGX "incestus"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Inzest bezeichnet im kirchenrechtlichen Kontext eine verbotene sexuelle Beziehung oder Ehe zwischen Personen, die aufgrund von Verwandtschaft oder Schwägerschaft innerhalb der kanonisch festgelegten Grade miteinander verbunden sind."@de ;
    skos:example "RG III 00691: […] et absol. de reatu incesti […]"@la .

:Irregulaerer_Prozessausgang a owl:Class ;
    rdfs:label "Irregulärer Prozessausgang"@de ;
    rdfs:subClassOf :Prozessausgang ;
    skos:definition "Der Prozess endet ohne ein Urteil."@de .

:Irregularitaet a owl:Class ;
    rdfs:label "Irregularität"@de ;
    :stringInRG "irreg."@la ;
    :stringInRGX "irregularitate"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition """"bezeichnet alle Hindernisse, zeitl. oder dauernder Natur, die nach Kirchenrecht dem Empfang der Weihe entgegenstehen oder die Ausübung der Weihe hindern (Sanktion: Unerlaubtheit, nicht Ungültigkeit). Auswirkungen im Benefizialrecht sind umstritten. Die Unterscheidung zw. I. und Weihehindernissen ist jüngsten Datums (C.i.c. 1917). Im NT finden sich Eignungserfordernisse für Episkopat und Diakonat: Apg 6, 3; 1 Tim 3, 1-13; Titus 1, 6-9 (Apostol. Regel). Wer dieser Regel nicht entsprach, wurde später als irregulär angesehen. In der Patristik bildeten sich die ersten I.en. In der Zeit Alexanders III. bis zu Gregor IX. entstand das »I.s-Recht«. Der Begriff "I." wird zum ersten Mal von Rufinus (1190 zu D. 5 c. 3) verwendet. Auf →Goffredus de Trano († 1245) oder Innozenz III. geht die Unterscheidung von »i. ex defectu« und »i. ex delicto« zurück. Innozenz IV. hat den Sprachgebrauch endgültig eingeführt. Das »I.s-Recht« ist Nahtstelle zw. Leben und Recht der Kirche, seine Darstellung fast ein Kompendium des Klerikerrechtes (noch bei Hinschius). »I. ex defectu«: Alter, körperl. Gebrechen, mangelnder Vernunftgebrauch, Neugetaufte, Mangel der Herzensmilde, Eheschließung, Infamie, unehel. Geburt, Mangel der erforderl. Kenntnisse und Vorbildung, u. a. - »I. ex delicto«: Apostasie, Häresie, häret. Schisma, Mißbrauch der Weihegewalt, Mord und Totschlag, zufällige Tötung oder Verstümmelung eines Menschen, Abortus nach der Beseelung. I.en können fakt. (bei den »i. ex defectu«) oder rechtl. (→Dispens) beseitigt werden. Bei Frauen liegt nicht I., sondern absolute Weiheunfähigkeit vor." (R. Puza, "Irregularität", in: LexMA 5, Sp. 663-664).

"Häufig wird um eine Dispens von Irregularität nachgesucht, die dann gegeben ist, wenn ein kanonisches Hindernis zum Empfang oder zur Ausübung der Weihen vorliegt. In den Lehrbüchern des Kirchenrechts wird dabei zwischen irregularitas ex defectu (etatis, corporis, natalium) und irregularitas ex delicto unterschieden. Eine Dispensatio wegen def. et. wird z. B. so lauten:
N.N. .... in 22. sue et. an. constit.: de disp. ad quodcumque benef., n. o. def. et.
Auf den Zusatz ", n. o. def. et. " kann verzichtet werden, weil das unkanonische Alter und die Bitte um Dispens vorher genannt werden.
Um die irregularitas ex delicto geht es im folgenden Fall. In den narrationes von Suppliken sind solche delicta, die zu einer irregularitas führen, oft ausführlich wiedergegeben, nämlich Totschlag (z. B. in Notwehr), irgendwelche Handlungen, die zum Tod eines Menschen führen, Verstümmelungen, simonistischer Empfang eines Benefiziums etc. Im Regest wird die narratio in aller Kürze zusammengefasst, eingeleitet durch das Partizip (inter al.referens - gegebenfalls in extenso - quod) referens quod... (zu berücksichtigen sind alle Eigennamen, Angaben zum Alter der vorkommenden Personen, Zeitangaben). Nach dem Doppelpunkt genügt in der Regel die Formulierung: de disp. sup. irreg. Damit im Zusammenhang stehende Begriffe wie absolutio a reatu, abolitio inhabilitatis (inhabilitas ergibt sich beim Empfang von Weihen), abolitio macule infamie (Aufhebung des Makels des üblen Rufes, der mit der Würde des Priesteramts unvereinbar ist) werden in der Regel nicht eigens zum Ausdruck gebracht. Was die Pfründen des mit irregularitas behafteten Petenten betrifft, so wird im Regest allenfalls eine neuerliche provisio oder eine Dispens zum Empfang weiterer Benefizien erwähnt." (RG Bearbeitungshinweise, S. 52)"""@de ;
    skos:example "RG I 00064: […] disp. super irreg. […]"@la,
        "RG III 00936: Henricus Sweryn presb. Wladislav. dioc. disp. super def. etat. ac abol. irreg., quia indebite se fecerat ad sacr. ord. prom. 16 mart. 1415 L 182 36."@la,
        "RG III 00936: […] disp. super def. etat. ac abol. irreg., quia indebite se fecerat ad sacr. ord. prom. 16 mart. 1415 L 182 36."@la,
        "RG III 01758: Otto de Bulfeshem monach. mon. s. Pauli e. m. Vrbis, subdiac., qui a Bonif. IX. lic. transgr. ex ord. Min. ad o. s. Ben. assec. est absol. de irreg. 14 iun. 1414 L 176 81v."@la,
        "RG IV 00088: […] disp. sup. irreg. quia excom. fuit propter pecuniam Nicolao Bik cler. debitam […]"@la .

:Jerusalemreise a owl:Class ;
    rdfs:label "Jerusalemreise"@de ;
    :stringInRG "sepulcrum dominicum"@la,
        "ultramarina"@la ;
    rdfs:subClassOf :Reise ;
    skos:definition "Eine Jerusalemreise bezeichnet eine Pilgerfahrt nach Jerusalem zu den heiligen Stätten, die aus religiösen Motiven unternommen wird und häufig mit Buß- oder Gelübdezusammenhängen verbunden ist."@de ;
    skos:example "RG I 03241: […] lic. transeundi in partes ultramarinas […]"@la,
        "RG IV 00861: […] de lic. visitandi sepulcrum dominicum […]"@la .

:Johanniter a owl:Class ;
    rdfs:label "Johanniter"@de ;
    :stringInRG "s. Johannis Jerus."@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Johanniter sind ein religiöser Orden. \"Der Johanniter-Orden geht auf ein Pilgerhospital in Jerusalem zurück und entstand 1099. Eine eigene Regel entstand wahrscheinlich um 1130, die päpstliche Anerkennung erfolgte jedoch erst 1154. Zum Ordensauftrag zählten neben caritativ-seelsorgerlichen auch militärische Aufgaben, die zunehmend das Wirken des Ordens bestimmten. Hauptsitz der Johanniter war bis 1187 Jerusalem, danach Akko. Nach dem Fall Akkons 1291 zogen sie sich zuerst nach Zypern, dann nach Rhodos zurück, wo sie eine eigene staatliche Existenz aufbauten und eine große Bedeutung in der Mittelmeerpolitik und in den Kreuzzügen gegen die Muslime erlangten. Als die Osmanen 1522 Rhodos eroberten, wichen die Johanniter auf die Insel Malta aus. Seit dieser Zeit tritt die Bezeichnung Malteserorden auf. Während der Französischen Revolution verlor der Orden seine Besitztümer in Frankreich und 1798 Malta.\" (https://database.factgrid.de/wiki/Item:Q174766)"@de .

:Jubilaeumsablass a owl:Class ;
    rdfs:label "Jubiläumsablass"@de ;
    :stringInRG "indulg. iubilei"@la ;
    rdfs:subClassOf :Ablass ;
    skos:definition "in Jubiläumsablass ist ein im Zusammenhang mit einem Jubiläumsjahr gewährter Ablass."@de .

:Kaemmerer_im_Stift a owl:Class ;
    rdfs:label "Kämmerer im Stift"@de ;
    :stringInRGX "camerarius"@la ;
    rdfs:subClassOf :Stiftsamt_Amt ;
    skos:definition "Ein Kämmerer im Stift ist ein Stiftsamtsträger mit Zuständigkeit für Kammer-, Haushalts- oder Vermögensaufgaben des Stifts. Zu seinen Aufgaben konnte die Einsetzung weltlicher Unterkämmerer gehören, die mit Arbeiten im Dormitorium betraut waren. Vgl. Wentz/Schwineköper 1,1, S. 145."@de ;
    skos:editorialNote "Die Bezeichnung camerarius ist kontextabhängig zu prüfen, da sie unterschiedliche Kämmererämter bezeichnen kann, insbesondere den päpstlichen Kamerar, den weltlichen Kämmerer oder den Kämmerer im Stift."@de ;
    skos:example "RG I 00748: Fridericus de Luczelstein camerarius eccl. Argent. supplic. pro fratre suo Volmaro S 44 180."@la .

:Kaemmerer_weltlich a owl:Class ;
    rdfs:label "Kämmerer weltlich"@de ;
    :stringInRGX "camerarius"@la ;
    rdfs:subClassOf :Herrschaftsnahe_Verwaltungs-_und_Hofaemter ;
    skos:definition "Ein weltlicher Kämmerer (camerarius) ist ein Hof- oder Verwaltungsamt, dessen Inhaber für Kammer- und Finanzangelegenheiten eines weltlichen Herrschaftsträgers zuständig ist."@de ;
    skos:editorialNote "Die Bezeichnung camerarius kann kontextabhängig unterschiedliche Kämmererämter bezeichnen, insbesondere den päpstlichen Kamerar, den weltlichen Kämmerer oder den Kämmerer im Stift."@de ;
    skos:example "RG II 05970: Nicolaus d. Nytzek (Nitzel) domic. Wratislav. Wenceslai Rom. et Boemie regis camerarius plen. 3 apr. 1397 L 45 170v."@la .

:Kaiserliche_Kurie a owl:Class ;
    rdfs:label "Kaiserliche Kurie"@de ;
    :stringInRG "imper. cur."@la ;
    rdfs:subClassOf :Kurie ;
    skos:definition "Die kaiserliche Kurie ist die zentrale Hof- und Verwaltungsinstitution des römisch-deutschen Kaisers, die ihn bei Regierung, Rechtsprechung, Diplomatie und Urkundenausstellung unterstützt."@de ;
    skos:example "RG IX 00483: Bernhardus Keyß (Kreiß) de Lindenfels armig. Spiren. dioc. litig. coram Johanne nob. viro com. in Sults iudice imper. cur. in Rotwil Constant. dioc. contra Fridericum nob. virum com. Zwenbrucken Spiren. dioc. sup. quibusdam bonis et iuribus in d. dioc. de committ. in partibus 14. ian. 1469 S 636 184rs, m. L 679 84rs."@la .

:Kalandsbruderschaft a owl:Class ;
    rdfs:label "Kalandsbruderschaft"@de ;
    :stringInRG "fr. kalend."@la,
        "kalend. fr."@la ;
    rdfs:subClassOf :Religioese_Laienvereinigung ;
    skos:definition "Kalandsbrüder sind Angehörige einer spätmittelalterlichen geistlichen Bruderschaft aus Klerikern und Laien, deren Bezeichnung auf die regelmäßigen Zusammenkünfte am ersten Tag des Monats verweist. Vgl. E. Hoffmann, „Kaland“, in: LexMA 5, Sp. 864–865."@de ;
    skos:example "RG II 00851: Bertrandus de Moer rect. alt. s. Crucis in par. eccl. op. Wretzen Brandenburg. dioc. f. gr. de benef. ad coll. fr. kalend. in par. eccl. s. Nicolai in Godebutz d. dioc., in Molne Razeburg. dioc., n. o. benef. ad coll. fr. kalend. in par. eccl. s. Marie in Berlin Brandenburg. dioc., in Bernow d. dioc. dim. quoad cur., 9 nov. 1398 L 70 253."@la .

:Kammer a owl:Class ;
    rdfs:label "Kammer"@de ;
    :stringInRG "cam. ap."@la ;
    :stringInRGX "camera"@la ;
    rdfs:subClassOf :Kuriale_Institution ;
    skos:definition "Die Apostolische Kammer ist eine kuriale Institution, die als zentrale Finanzverwaltung der päpstlichen Kurie fungierte. Sie ist von der geheimen Kammer des Papstes, der Kammer der Kardinäle, der camera Urbis, den Kammern der Provinzen und der Datarie zu unterscheiden. Vgl. Th. Frenz, „Camera“, in: LexMA 5, Sp. 889."@de ;
    skos:example "RG IV 00047: […] de officio notariatus curie aud. cam. ap. […]"@la .

:Kammergulden a owl:Class ;
    rdfs:label "Kammergulden"@de,
        "florenus auri de camera"@la ;
    :stringInRG "adc."@la,
        "fl. adc."@la,
        "fl. auri"@la ;
    rdfs:subClassOf :Gulden ;
    skos:definition "Eine im RG vorkommende Währungseinheit."@de .

:Kammernotar a owl:Class ;
    rdfs:label "Kammernotar"@de,
        "notarius camere"@la ;
    :stringInRGX "notarius curie camere ap."@la ;
    rdfs:subClassOf :Kuriennotar ;
    skos:definition "Ein Kammernotar ist ein der Apostolischen Kammer zugeordneter Notar, der finanz- und verwaltungsbezogene Rechtsakte protokollierte und beurkundete. Vgl. RG 3, S. 29*; Thomas Frenz, „Notarius“, in: LexMA 6, Sp. 1275–1276."@de ;
    skos:example "RG 1/2686: Ludovicus Ryman cler. Magunt. dioc. notarius curie camere ap. de benef. ad coll. cap. eccl. s. Severi Erforden. dicte dioc. S 47 30 v."@la,
        "RG IV 08855: Johannes Quentin (de Odesloe) fit notarius curie causarum cam. ap. vac. p. res. Johannis Arnoldi de Hoya cler. Bremen. 16 nov. 1424 DC 8 253v."@la .

:Kammerregister a [ a owl:Restriction ;
            owl:onProperty :ist_Teil_von_Ueberlieferungseinheit ;
            owl:someValuesFrom :Kuriale_Ueberlieferungseinheit ],
        :Kuriale_Ueberlieferungseinheit,
        owl:NamedIndividual ;
    rdfs:label "Kammerregister"@de .

:Kanonisches_Recht a owl:Class ;
    rdfs:label "Kanonisches Recht"@de ;
    :stringInRG "in decr."@la,
        "in decretis"@la,
        "iur. can."@la,
        "iure can."@la,
        "iure canonico"@la ;
    rdfs:subClassOf :Recht ;
    skos:definition "Kanonisches Recht bezeichnet eine Unterklasse von Recht, die die von kirchlichen Autoritäten gesetzten Normen zur Regelung der kirchlichen Ordnung, Disziplin und Rechtsprechung umfasst."@de ;
    skos:example "RG 4/133: Albertus Echte (de Echte) cler. Magunt. bac. in iure can. bac. in decr. de conf. can. et preb. eccl. s. crucis Northusen. Magunt. dioc. vac. p. o. Wernheri Kalen acc. p. J. aep. Magunt., n. o. par. eccl. in Flerszheim ac vicar. in eccl. s. Petri Northunen. et in par. eccl. in Dudirstad d. dioc. necnon can. et preb. eccl. s. Martini Hilgenstaden. d. dioc. acc. ad preces primarias Sigismundi regis 15 ian. 1418 S 109 50r, L 194 178v."@la .

:Kanonissenstift a owl:Class ;
    rdfs:label "Kanonissenstift"@de ;
    rdfs:subClassOf :Stift ;
    skos:altLabel "Frauenstift"@de ;
    skos:definition "Ein Kanonissenstift ist ein Stift, in dem Kanonissen, häufig Frauen adliger Herkunft, ohne Ordensgelübde nach eigenen Ordnungen und aus dem Stiftungsvermögen gemeinschaftlich leben."@de ;
    skos:example "RG VI 01123: Elsa de Erpach canonissa eccl. in Freden Monast. dioc. […]"@la .

:Kanonissin a owl:Class ;
    rdfs:label "Kanonissin"@de ;
    :stringInRG "can."@la ;
    :stringInRGX "canonissa"@la ;
    rdfs:subClassOf :Stiftsamt_Amt ;
    skos:definition "Eine Kanonissin ist eine Frau, meist adliger Herkunft, die als Mitglied eines Frauenstifts in einer klosterähnlichen geistlichen Gemeinschaft lebte, ohne notwendig Ordensgelübde abzulegen. Säkular-Kanonissinnen verfügten über Präbenden, konnten Privatbesitz behalten und waren teilweise zu individueller Lebensführung sowie zeitweiliger oder dauernder Entfernung vom Stift berechtigt. Vgl. M. Parisse, „Kanonissen“, in: LexMA 5, Sp. 907–908."@de ;
    skos:example "RG VI 01123: Elsa de Erpach canonissa eccl. in Freden Monast. dioc. rem. plen. 7. dec. 50 L 462 243rs, l. b. dec. 1450 T 7 97r."@la .

:Kantor a owl:Class ;
    rdfs:label "Kantor"@de ;
    :stringInRG "cant."@la,
        "cantor."@la ;
    :stringInRGX "cantor"@la ;
    rdfs:subClassOf :Stiftsamt_Leitung ;
    skos:altLabel "Vorsänger"@de ;
    skos:definition "Ein Kantor ist ein Amtsträger an einer Kathedral-, Kollegiat- oder Stiftskirche, der für die Leitung des liturgischen Gesangs zuständig ist. Seit dem 10. Jahrhundert konnte das Kantorenamt an Kathedral- und Kollegiatkirchen eine präbendierte Dignität bilden. Im Gottesdienst leitete der Kantor die Gesänge und konnte im Chor den abwesenden superior maior der Gemeinschaft vertreten. Vgl. J. F. Angerer/D. v. Huebner, „Cantor“, in: LexMA 2, Sp. 1464–1465."@de ;
    skos:example "RG VIII 00074: Albertus Blaier (Blaur) de disp. retin. prepos. eccl. s. Stephani Constant. (10 m. arg. ) unac. cantor. eccl. Constant. (10 m. arg. ) quam obtin. 28. feb. 1460 S 527 24vs."@la .

:Kanzler a owl:Class ;
    rdfs:label "Kanzler"@de ;
    :stringInRGX "cancellarius [Sigismundi] imper."@la ;
    rdfs:subClassOf :Herrschaftsnahe_Verwaltungs-_und_Hofaemter ;
    skos:definition "in Kanzler ist ein herrschaftsnaher Amtsträger, der eine weltliche Kanzlei leitet oder an ihrer Leitung beteiligt ist und Aufgaben der Beurkundung, Verwaltung und politischen Beratung wahrnehmen kann. Vgl. Csendes, „Kanzlei, Kanzler“, in: LexMA 5, Sp. 910–912."@de ;
    skos:example "RG V 00954: Caspar (Guaspar(rus), Ghaspar) Slick (Sclick) (de Egra) com. palatinus, nob. vir cancellarius [Sigismundi] imper.: assign. 200 fl. p.m. Cosme et Laurentii de Medicis pro certis negotiis pape p. eum peragendis 28. iul. 1433 M 827 159v."@la .

:Kapelle_einer_religioesen_Gemeinschaft a owl:Class ;
    rdfs:label "Kapelle einer religiösen Gemeinschaft"@de ;
    :stringInRGX "Capel. s. Crucis in mon. B. o. Prem. Havelberg. dioc."@la,
        "capella dom. s. Antonii o. s. Aug."@la ;
    rdfs:subClassOf :Kapelle ;
    skos:altLabel "Klosterkapelle"@de,
        "Stiftskapelle"@de ;
    skos:definition "Eine Kapelle, die räumlich, rechtlich oder funktional einem Kloster, Stift oder Ähnlichem zugeordnet ist und der Liturgie oder Andacht dient."@de ;
    skos:example "RG 2/6985: Temptzin | capella dom. s. Antonii o. s. Aug. Zwerin. dioc.: indulg. ad instar eccl. s. Marci de Venetiis 13 apr. 1400 L 80 147."@la,
        "RG 9/597: Capel. s. Crucis in mon. B. o. Prem. Havelberg. dioc."@la .

:Kardinalbischof a owl:Class ;
    rdfs:label "Kardinalbischof"@de ;
    :stringInRG "ep. card."@la ;
    rdfs:subClassOf :Kardinal ;
    skos:definition "Ein Kardinalbischof ist ein Bischof, der zugleich die Kardinalswürde innehat und dem bischöflichen ordo des Kardinalskollegiums angehört."@de ;
    skos:example "RG II 00305: Alardus Johannis Alardi de Molendino script. abbrev. fam. cap. Philippi Ostien. ep. card. prov. de can. sub expect. preb. Warm., n. o. can. et preb. Traiect., lit. sup. can. et preb. mai. eccl. s. Sebastiani Magdeburg. dim., can. et preb. mai. Paderburn. dim., can. sub expect. preb. Wratislav., dign. in civ. vel. dioc. Traiect. vacat., benef. ad coll. ep. etc. Leod. dim. quoad cur., 9 nov. 1389 L 3 188."@la .

:Kardinaldiakon a owl:Class ;
    rdfs:label "Kardinaldiakon"@de ;
    :stringInRG "diac. card."@la ;
    rdfs:subClassOf :Kardinal ;
    skos:definition "Ein Kardinaldiakon ist ein Diakon, der zugleich die Kardinalswürde innehat und dem diakonalen ordo des Kardinalskollegiums angehört."@de .

:Kardinalpriester a owl:Class ;
    rdfs:label "Kardinalpriester"@de ;
    :stringInRG "presb. card."@la ;
    rdfs:subClassOf :Kardinal ;
    skos:definition "Ein Kardinalpriester ist ein Priester, der zugleich die Kardinalswürde innehat und dem priesterlichen ordo des Kardinalskollegiums angehört."@de ;
    skos:example "RG VII 00266: Bertoldus Nathyeyse al. Castede cler. Magunt. dioc. Johannis tit. s. Clementis presb. card. fam. nullum benef. obtin. de prerog. fam. ap. quoad assec. benef. 14 mart. 1458 S 507 174r."@la .

:Karmeliter a owl:Class ;
    rdfs:label "Karmeliter"@de ;
    :stringInRG "b. Marie Carmelitarum"@la,
        "o. Carm."@la ;
    rdfs:subClassOf :Orden ;
    skos:altLabel "Karmeliten"@de ;
    skos:definition "Die Karmeliter sind ein religiöser Orden. \"Die Karmeliter entstanden als eine kontemplativ geprägte Gemeinschaft lateinischer Eremiten auf dem Berg Karmel. Als die Kreuzzüge scheiterten, wanderten die Karmeliten nach Europa, wo der Bettelorden aufblühte. Einsamkeit, Enthaltsamkeit und Gebet wurden streng praktiziert. Sie erhielten zwischen 1206 und 1214 eine erste Regel. 1249 (Köln) und 1252 (Würzburg) entstanden die ersten Niederlassungen im deutschsprachigen Raum. Der reformierte Zweig wurde 1593 zu einem eigenen Orden, die Unbeschuhten Karmeliten (Ordo Carmelitarum Discalceatorum). Die beiden Ordenszweige bilden seither zwei selbständige Orden. Die Reformation führte zur Auflösung der böhmischen und sächsischen Provinzen, die ober- und niederdeutschen Provinzen überlebten und blieben bis zur Säkularisation bestehen.\" (https://database.factgrid.de/wiki/Item:Q143827)"@de .

:Kartaeuser a owl:Class ;
    rdfs:label "Kartäuser"@de ;
    :stringInRG "Carthusiensibus"@la,
        "domum Carthusien."@la,
        "domum Cartus."@la,
        "domum Cartusien."@la,
        "domus Cartusien."@la,
        "mon. Cartus."@la,
        "ord. Cartus."@la ;
    rdfs:subClassOf :Orden ;
    skos:altLabel "Karthäuser"@de ;
    skos:definition "Die Kartäuser sind ein religiöser Orden. \"Der Kartäuserorden geht auf den hl. Bruno von Köln (1032–1101) zurück, der diesen strengen Reformorden 1084 in der Nähe von Chartreuse gründete. Die 1127 verfassten Konstitutionen wurden 1133 von Papst Innozenz II. († 1143) approbiert. Das Klosterleben der Kartäuser ist geprägt durch ein strenges Armuts- und Schweigegebot. Die Mönche sollten in eigenen Häusern oder Zellen alleine leben und kamen nur zu bestimmten Gebetszeiten und zu Sonn- und Feiertagen in der Gemeinschaft zusammen. Im 12. Jahrhundert breitete sich der Kartäuserorden vor allem in Frankreich aus, dann auch in den europäischen Nachbarländern. Der Orden spielte eine wichtige Rolle in der klösterlichen Reformbewegung des 11. und 12. Jahrhunderts.\" (https://database.factgrid.de/wiki/Item:Q394850)"@de .

:Kassation a owl:Class ;
    rdfs:label "Kassation"@de ;
    :stringInRG "cass."@la ;
    :stringInRGX "cassatio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Kassation ist die förmliche Aufhebung oder Nichtigerklärung eines Urteils, Rechtsakts, Artikels oder sonstigen rechtlich relevanten Schriftstücks durch eine zuständige kirchliche Autorität."@de ;
    skos:editorialNote """Bezug zu Objekten: 
- Güterentfremdung (alienatio bonorum)
- Gewohnheit (consuetudo)
- Wahl (electio)
- Interdikt
- Littera
- Mandat
- Pfründentausch (permutatio)
- Statut
- Urteil (sententia)
- Prozess (processus)
- Pension
- Bestimmung (constitutio)

Bezug zu anderen Gnadenerweisen: 
- Exemption
- Bestätigung
- Inkorporation
- Unklare_Gnade
- Absolution
- Bestätigung (confirmatio)
- einfache Provisio"""@de ;
    skos:example "RG II 02980: […] lic. cass. quaedam eccl. mai. statuta […]"@la,
        "RG III 00192: Albertus el. Ratisbon. cass. articuli de collecta etc. per capit. eccl. Ratisbon. post ob. Johannis ep. confecti et ab Alberto post elect. suam iurati 20 febr. 1411 L 145 40v."@la .

:Kathedrale a owl:Class ;
    rdfs:label "Kathedrale"@de ;
    :stringInRG "cathedr. eccl."@la ;
    :stringInRGX "eccl. cathedralis"@la,
        "ecclesia cathedralis"@la ;
    rdfs:subClassOf :Kirche ;
    skos:definition "Eine Kathedrale ist die Hauptkirche eines Bistums und Sitz des Bischofs. Das Wort „Kathedrale“ leitet sich vom griechischen kathedra ab, was „Sitz“ bedeutet (gemeint ist der Bischofssitz)."@de .

:Kauf a owl:Class ;
    rdfs:label "Kauf"@de ;
    :stringInRGX "emptionem"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Kauf bezeichnet den Erwerb einer Sache durch eine Geldzahlung."@de ;
    skos:example "RG III 00638: Esszlingen hosp. paup. situm in op. Constant. dioc.: conf. emptionem pratorum ac al. bonorum in villa Diczisow Constant. dioc. ac donationem iuris patron. super par. eccl. in dicta villa ex possess. Eberhardi Burgermaister incole dicti op. factam 22 oct. 1411 L 157 113."@la .

:Kellner_im_Kloster a owl:Class ;
    rdfs:label "Kellner im Kloster"@de ;
    :stringInRGX "cellerarius"@la ;
    rdfs:subClassOf :Klosteramt_Amt ;
    skos:altLabel "Kellerer"@de ;
    skos:definition "Ein Kellner im Kloster ist ein Klosteramt, dessen Inhaber die Vorräte des Klosters beaufsichtigt, insbesondere bei ihrer Verteilung. Vgl. Wentz/Schwineköper 1,1, S. 134."@de ;
    skos:editorialNote "vgl. Kellner im Stift"@de ;
    skos:example "RG V 08341: Simon cellerarius et can. mon. Nuemburg. o. s. Aug. Patav. dioc. lic. elig. confess. 28. apr. 1436 L 346 276v."@la .

:Kellner_im_Stift a owl:Class ;
    rdfs:label "Kellner im Stift"@de ;
    :stringInRGX "cellerarius"@la ;
    rdfs:subClassOf :Stiftsamt_Amt ;
    skos:altLabel "Kellerer"@de ;
    skos:definition "Ein Kellner im Stift ist ein Stiftsamtsträger, dem die Aufsicht über die Verteilung der Vorräte oblag. Vgl. Wentz/Schwineköper 1,1, S. 134."@de ;
    skos:editorialNote "Vgl. Kellner im Kloster"@de .

:Kirchenfabrikvorsteher a owl:Class ;
    rdfs:label "Kirchenfabrikvorsteher"@de,
        "magister fabrice"@la ;
    :stringInRG "mag. fabrice"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:altLabel "Kirchmeister"@de ;
    skos:definition "Ein Kirchenfabrikvorsteher ist eine mit der Verwaltung und Finanzierung der baulichen Angelegenheiten einer Kirche betraute Person."@de ;
    skos:example "RG IV 07678: ... custos et mag. fabrice eccl. August.: indulg. pro eccl. August. 25 aug. 1428 L 283 159."@la .

:Kirchenprovinz a owl:Class ;
    rdfs:label "Kirchenprovinz"@de ;
    :stringInRGX "provincia"@la ;
    rdfs:subClassOf :Ort ;
    skos:definition "Eine Kirchenprovinz ist ein Zusammenschluss mehrerer benachbarter Diözesen unter der Leitung eines Erzbischofs (Metropoliten), dessen Erzdiözese das kirchliche Zentrum bildet. Sie bildet die größte kirchliche Verwaltungseinheit."@de ;
    skos:example "RG IV 03111: Fredericus de Parsberg dec. Ratisbon.: constit. nuntius et collector generalis in provincia Salzeburg. excepta parte Patav. dioc. in qua plene Alberto duci Austrie obeditur 1 dec. 1427 V 351 31."@la .

:Klarissen a owl:Class ;
    rdfs:label "Klarissen"@de ;
    :stringInRG "o. s. Clare"@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Klarissen sind ein religiöser Orden. \"Der Frauenorden der Klarissen wurde 1212 von Franziskus und Klara von Assisi mit einer ersten Niederlassung in S. Damiano gegründet. Die Klarissen bestehen in enger Bindung an den Franziskaner-Orden und leben im Bemühen um die Nachfolge Christi in höchster Armut. Die 1247 von Klara von Assisi konzipierte und 1253 durch Innozenz IV. approbierte Ordensregel galt nur für S. Damiano und wenige andere Klöster. Infolge einer neuen 1263 durch Urban IV. approbierten Regel, die unter anderem den Güterbesitz gewährte, kam es zu zwei Observanzen: Den 'armen' Klarissen mit Klara-Regel und den 'reichen' Klarissen mit Urban-Regel, den Urbanistinnen. Eine Reformbewegung zur Wiederherstellung der Einheit im Orden führte im 16. Jahrhundert zur Gründung der Klarissen-Kapuzinerinnen mit radikalem Armutspostulat, strenger Klausur und intensivem Gebetsleben.\" (https://database.factgrid.de/wiki/Item:Q396811)"@de .

:Kleriker a owl:Class ;
    rdfs:label "Kleriker"@de ;
    :stringInRG "cler."@la ;
    rdfs:subClassOf :Kirchlicher_Stand ;
    skos:definition "Ein Kleriker ist eine Person, die eine kirchliche Weihe empfangen hat oder in der Überlieferung mit einem kirchlichen Amt bzw. mit der Bezeichnung clericus aufgeführt wird."@de .

:Klostereintritt a owl:Class ;
    rdfs:label "Klostereintritt"@de ;
    :stringInRGX "mon. ingredi"@la,
        "ord. ingressus"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Klostereintritt bezeichnet den rechtlich geregelten Vorgang des Eintritts einer Person in ein Kloster."@de ;
    skos:example "RG I 00021: […] lic. ingrediendi in mon. de Mazmon. Basil. dioc. […]"@la,
        "RG V 00313: Andreas Remberti Andreas Remberti prof. o. fr. herem. s. Aug., domum Osnaburg. d. ord. ingressus lic. se transf. ad aliquod mon. sub capit. mon. de Windesim Traiect. dioc. ord. can. reg. de stricta observ. 7. ian. 1439 L 362 287rs."@la .

:Klosterflucht a owl:Class ;
    rdfs:label "Klosterflucht"@de ;
    :stringInRGX "apostasia"@la,
        "mon. illicite exivit"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Klosterflucht bezeichnet im kirchenrechtlichen Kontext das unerlaubte Verlassen eines Klosters durch ein Ordensmitglied unter Verletzung der klösterlichen Verpflichtungen, insbesondere des Gehorsams und der Stabilität."@de ;
    skos:example "RG IV 00069: […] de absol. quod olim de mon. in Clingental o. s. Aug. Basil. et postea de mon. in Riintal o. Cist. illicite exivit […]"@la,
        "RG IX 00294: […] ab apostasie reatu et excom. sent. absol. […]"@la .

:Klostergemeinschaft a owl:Class ;
    rdfs:label "Klostergemeinschaft"@de ;
    :stringInRG "abb. etc."@la,
        "prep. etc. mon."@la ;
    rdfs:subClassOf :Personengruppe ;
    skos:definition "Eine Klostergemeinschaft ist eine Personengruppe, die aus dem Vorsteher eines Klosters und dem zugehörigen Konvent besteht."@de .

:Klostergruendung a owl:Class ;
    rdfs:label "Klostergründung"@de ;
    :stringInRG "fund. mon."@la ;
    rdfs:subClassOf :Gruendung ;
    skos:definition "Klostergründung bezeichnet den rechtlich geregelten Vorgang der Errichtung eines neuen Klosters."@de ;
    skos:example "RG VI 01299: Fredericus R. R. lic. fund. mon. s. Aug. ex par. eccl. in nova civit. Salzeburg. dioc. necnon indulg. sup. pontifical. pro prep. d. mon. ac prep. mon. in Varaw et in Stentz o. s. Aug. d. dioc. necnon lic. bened. d. mon. pro abb. mon. s. Trinitatis nove civit. o. Cist. d. dioc. 7. apr. 1452 V 398 2r-3v."@la .

:Klosterkirche a owl:Class ;
    rdfs:label "Klosterkirche"@de ;
    :stringInRGX "eccl. mon. Dalen o.Cist. e.m. Magunt."@la ;
    rdfs:subClassOf :Kirche ;
    skos:definition "Eine Klosterkirche ist die zentrale Kirche einer klösterlichen Gemeinschaft. Sie dient hauptsächlich dem Stundengebet, der Messfeier und der klösterlichen Liturgie."@de ;
    skos:example "RG VI 00017: Adam Tragas presb. de nova prov. de alt. s. Margarete in eccl. mon. Dalen o.Cist. e.m. Magunt. (24 m.arg. ), ad quod vac. p.o. Johannis Rumelfels present. fuit p. patron., n.o. vicar. in eccl. b. Marie ad grad. Magunt. (4) 19. nov. 1450 S 446 250rs."@la .

:Klosterreform a owl:Class ;
    rdfs:label "Klosterreform"@de ;
    :stringInRG "visitandi et reformandi mon."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Klosterreform bezeichnet Maßnahmen zur Erneuerung und Neuordnung des klösterlichen Lebens, insbesondere zur Wiederherstellung oder Verschärfung der Ordensdisziplin und Verwaltung."@de ;
    skos:example "RG II 01505: […] m. reformandi et visitandi nonnulla mon. in Almania […]"@la,
        "RG IX 00033:[…] de fac. visitandi et reformandi mon. […]"@la .

:Klosterterritorium a owl:Class ;
    rdfs:label "Klosterterritorium"@de ;
    rdfs:subClassOf :Ort ;
    skos:definition "Weltliche Besitzung eines Klosters"@de .

:Klosteruebertritt a owl:Class ;
    rdfs:label "Klosterübertritt"@de ;
    :stringInRGX "ad mon. transferre"@la,
        "transeundi ad al. mon."@la,
        "transl. ad mon."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Der Übertritt von einem Kloster in ein anderes, vgl. Ordensübertritt."@de ;
    skos:example "RG II 05546: […] de transl. ad mon. Plag. Prem. o. Patav. dioc. […]"@la,
        "RG IX 00046: […] ad mon. b. Catherine in Eschenbach d. ord. Constant. dioc. se transtulit de lic. remanendi […]"@la,
        "RG IX 00156: […] de lic. transeundi ad al. mon. […]"@la .

:Kluniazenser a owl:Class ;
    rdfs:label "Kluniazenser"@de ;
    :stringInRG "o. Clun."@la ;
    rdfs:subClassOf :Benediktiner ;
    skos:altLabel "Cluniazenser"@de ;
    skos:definition "Die Kluniazenser sind ein religiöser Orden. Die Kluniazenser bezeichnen eine benediktinische Ordensgemeinschaft und Reformbewegung, die vom Kloster Cluny ausging."@de .

:Knappe a owl:Class ;
    rdfs:label "Knappe"@de ;
    :stringInRG "domic."@la ;
    :stringInRGX "domicellus"@la ;
    rdfs:subClassOf :Sozialer_Stand ;
    skos:altLabel "Junker [kurialer Ehrentitel]"@de ;
    skos:definition "Ein Knappe oder Junker ist ein junger adliger Mann, der sich in ritterlich-höfischer Ausbildung befindet oder einem Ritter bzw. Herrn dient"@de ;
    skos:example "RG 2/24: Bertoldus d. Zorn domic. et Clara quond. Henrici Gurteler nata mul. Argent. m. exig. tertiam partem dotis ( disp. sunt sup. matrim. ) 12 iun. 1389 DC 1 96."@la .

:Knappe_Amt a owl:Class ;
    rdfs:label "Knappe Amt"@de ;
    :stringInRGX "armiger"@la,
        "scutifer"@la ;
    rdfs:subClassOf :Dienst-_Schutz-_und_Aufsichtsaemter ;
    skos:definition "Ein Knappe ist ein junger Mann im Dienst eines ritterlichen oder fürstlichen Herrn, der entweder als ritterbürtiger Jugendlicher auf den Erwerb der Ritterwürde vorbereitet wird oder als einfacher Knappe niedrigerer Herkunft Hilfsdienste im Ritterheer übernimmt. Die einfachen Knappen bildeten in mittelalterlichen Ritterheeren einen deutlich größeren Anteil und waren insbesondere für Pferdeversorgung, Waffentransport und Rüstungshilfe zuständig. Vgl. Rösener, „Knappe“, in: LexMA 5, Sp. 1232–1233."@de ;
    skos:example "RG 4/319: Altmannus Hetzendorffer armiger Ratisbon. dioc. et uxor rem. plen. 3 iun. 1428 L 280 282v."@la,
        "RG III 00041: Fredericus de Arnhem fit supplic. cardinale de Baro scutifer 24 iul. 1409 M 8."@la .

:Koch a owl:Class ;
    rdfs:label "Koch"@de ;
    :stringInRGX "cocus"@la,
        "supracocus"@la ;
    rdfs:subClassOf :Beruf ;
    skos:definition "Ein Koch ist eine Person, die berufsmäßig Speisen zubereitet und für die Versorgung mit Mahlzeiten verantwortlich ist."@de ;
    skos:example "RG IV 07823: Johannes Herbordi de Bockenheim (Buckenheim; J. de Herbordi de Bocklenahem; J. H.) cler. Wormat. fit cocus coquine communis palatii et iurat 1 dec. 1417 LO 1 124."@la,
        "RG IV 09680: Johannes Walling (Wallingh) de Dissen (Deyssin) cler. Osnaburg. fit supracocus et iurat 1 dec. 1417 LO 1 123v."@la .

:Koenig_von_Boehmen a owl:Class ;
    rdfs:label "König von Böhmen"@de ;
    :stringInRGX "rex Boemie"@la ;
    rdfs:subClassOf :Koenig ;
    skos:definition "Der König von Böhmen ist der Regent des Königreiches Böhmen."@de ;
    skos:example "RG I 03692: Wenceslaus rex Boemie A 233 91."@la .

:Koenig_von_Daenemark a owl:Class ;
    rdfs:label "König von Dänemark"@de ;
    :stringInRGX "rex Dacie"@de ;
    rdfs:subClassOf :Koenig ;
    skos:definition "Der König von Dänemark ist der Regent des Königreiches Dänemark."@de ;
    skos:example "RG IV 02770: Ericus rex Dacie etc. (et Pomeranie dux) de lic. fundandi studium generale 26 ian. 1419 S 120 254."@la .

:Koenig_von_Frankreich a owl:Class ;
    rdfs:label "König von Frankreich"@de ;
    :stringInRGX "rex Francorum"@la ;
    rdfs:subClassOf :Koenig ;
    skos:definition "Der König von Frankreich ist der Regent des Königreiches Frankreich."@de ;
    skos:example "RG I 00331: Carolus rex Francorum v. Angelus, Clemens ep. Lodoven."@la .

:Koenig_von_Polen a owl:Class ;
    rdfs:label "König von Polen"@de ;
    :stringInRGX "regi Polonie"@la ;
    rdfs:subClassOf :Koenig ;
    skos:definition "Der König von Polen ist der Regent des Königreiches Polen."@de ;
    skos:example "RG III 00076: […] Casimiro regi Polonie […]"@la .

:Koenig_von_Rom a owl:Class ;
    rdfs:label "König von Rom"@de ;
    :stringInRGX "Romanorum rex"@la ;
    rdfs:subClassOf :Koenig ;
    skos:definition "Der König von Rom ist ein Herrschaftsträger mit dem Titel „König der Römer“ (rex Romanorum), der im Reichskontext den gewählten römisch-deutschen König bezeichnet."@de ;
    skos:example "RG II 00237: Wenzeslaus Rom. et Boemie rex notificant cardinales transitum Urbani VI. 16 oct. 1389 V 312 68."@la,
        "RG II 06693: Rupertus Bavarie dux et com. Palatinus et Elizabeth eius ux. Romanorum rex: m. ( August. Wormat. Herbip. Verden. ep. ), ut exigant decimam in Alamania Brabantia Flandria in subsidium d. regis qui quam celerrime Romam accessurus sit 1 oct. 1403 V 320 183v."@la .

:Koenig_von_Ungarn a owl:Class ;
    rdfs:label "König von Ungarn"@de ;
    :stringInRGX "rex Hungarie"@la ;
    rdfs:subClassOf :Koenig ;
    skos:definition "Der König von Ungarn ist der Regent des Königreiches Ungarn."@de ;
    skos:example "RG III 01944: Sigismundus rex Hungarie […]"@la .

:Koenigin_von_Polen a owl:Class ;
    rdfs:label "Königin von Polen"@de ;
    :stringInRGX "regina Polonie"@la ;
    rdfs:subClassOf :Koenigin ;
    skos:definition "Die Königin von Polen ist eine Frau, die entweder als regierende Königin oder als Ehefrau eines Königs den Titel einer Königin im Königreich Polen trägt."@de ;
    skos:example "RG II 08687: Wladislaus rex et Anna regina Polonie lic. celebrandi missam schismaticis etiam presentibus 7 nov. 1404 L 122 A 50v."@la .

:Koenigin_von_Ungarn a owl:Class ;
    rdfs:label "Königin von Ungarn"@de ;
    :stringInRGX "regina Ungarie"@la ;
    rdfs:subClassOf :Koenigin ;
    skos:definition "Die Königin von Ungarn ist eine Frau, die entweder als regierende Königin oder als Ehefrau eines Königs den Titel einer Königin im Königreich Ungarn trägt."@de ;
    skos:example "RG V 00156: […] quond. A. rex et regina Ungarie: fit mentio 20. apr. 1440 S 365 131v."@la .

:Koenigreich a owl:Class ;
    rdfs:label "Königreich"@de ;
    :stringInRGX "regnum"@la ;
    rdfs:subClassOf :Ort ;
    skos:definition "Ein Königreich ist ein großes, souveränes Herrschaftsgebiet, das von einem König regiert wird."@de ;
    skos:example "RG V 00156: Albertus R.R. Albertus (dux Austrie et marchio Moravie) [deinde Romanorum rex] dux Austrie et marchio Moravie et nob. mul. Elizabeth ux. papa refert se velocem nuntium ad Wladislaum regem Polonie misisse, ne d. rex expeditionem in regnum Bohemie faciat; se missurum solemnem ambaxiatorem annuntiat [= RTA XIII p. 516] 8. iun. 1438 V 359 98vs, Chigi D VII 101 80r."@la .

:Koenigselekt a owl:Class ;
    rdfs:label "Königselekt"@de,
        "rex electus"@la ;
    :stringInRGX "regem el."@la ;
    rdfs:subClassOf :Koenig ;
    skos:definition "Ein Königselekt (rex electus) ist eine rechtmäßig zum König gewählte Person, deren Herrschaft noch nicht durch Krönung oder vollständige Amtseinsetzung vollzogen ist."@de ;
    skos:example "RG III 01944: Sigismundus rex Hungarie, in Rom. regem el. de ante diem 11 mart. 1413 L 160 212."@la .

:Koerperlicher_Mangel a owl:Class ;
    rdfs:label "Körperlicher Mangel"@de,
        "defectus corporis"@la ;
    :stringInRG "def. corporis"@la ;
    :stringInRGX "defectus oculi"@la ;
    rdfs:subClassOf :Mangel ;
    skos:definition "Defectus corporis bezeichnet im kanonischen Recht eine dauerhafte körperliche Beeinträchtigung, die als rechtlicher Hinderungsgrund für den Empfang oder die Ausübung bestimmter kirchlicher Weihen und Ämter gelten kann."@de ;
    skos:example "RG I 02625: […] disp. super def. corporis (digitorum carentia) […]"@la,
        "RG IV 01029: Bertoldus Bock cler. Magunt. disp. sup. defectu oculi 11 dec. 1422 L 233 189r."@la .

:Kollator a owl:Class ;
    rdfs:label "Kollator"@de ;
    :stringInRG "coll."@la ;
    :stringInRGX "collator"@la ;
    rdfs:subClassOf :Funktion ;
    skos:definition "Ein Kollator ist diejenige Person oder Institution, die das Recht hat, eine Pfründe zu besetzen (Kollaturrecht, collatio)."@de ;
    skos:example "RG III 00004: […] gr. de 1 seu 2 benef. ad coll. ep. etc. Traiect. ac prep. et capit. eccl. s. Lebuini Dauentr.Traiect. dioc. […]"@la .

:Kollegiatstift a owl:Class ;
    rdfs:label "Kollegiatstift"@de ;
    :stringInRGX "colleg. eccl."@la ;
    rdfs:subClassOf :Stift ;
    skos:altLabel "Kanonikerstift"@de ;
    skos:definition "Ein Kollegiatstift ist ein Stift von Weltgeistlichen an einer Kollegiatkirche, die keine bischöfliche Kathedrale ist."@de ;
    skos:example "RG IV 00218: […] n. o. can. et preb. colleg. eccl. Wildeshusen., vicar. in eccl. Paderburn., in s. Dionisii et Johannis Heruord., in par. eccl. in Ryndorp Osnaburg., Paderburn. et Colon. dioc. 29 ian. 1424 S 174 119v."@la .

:Kollektor a owl:Class ;
    rdfs:label "Kollektor"@de ;
    :stringInRG "collect."@la ;
    :stringInRGX "collector"@la ;
    rdfs:subClassOf :Funktion ;
    skos:definition "Ein Kollektor ist ein Beauftragter der Camera apostolica, der in einem bestimmten Gebiet oder für bestimmte Zahlungsarten der Kurie geschuldete Zahlungen wie Zehnten, Servitien, Annaten oder Nachlässe von Klerikern (Spolien) einzieht und entsprechende Zahlungsverpflichtungen ermittelt. Vgl. Frenz, Papstdiplomatik, „collector“."@de ;
    skos:example "RG III 00353: Bertoldus d. Diues (Rikem) al. Schomaker mag., script. litt. ap. et fam., prep. eccl. Lubic. nuntius ap. sed.: fit collect. in regno Polon. et provin. Gneznen. ac dioc. Culm. l mart. 1415 V 346 280v."@la .

:Kollektorie_I a owl:Class ;
    rdfs:label "Kollektorie (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG I"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string ;
    :stringInRG "C"^^xsd:string,
        "Collect."^^xsd:string,
        "K"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale I, Collectoriae"@la,
        "Archivio di Stato di Roma, Fondo Camerale Primo, Collectorie"@la,
        "Collectoriae"@la ;
    skos:definition """Kollektorie bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Überlieferung beinhaltet hauptsächlich Abrechnungen der päpstlichen Kollektoren; sie speist sich zum Teil auch aus den Avignonesischen Registern. (RG VII S. XVIII f.)"""@de ;
    skos:editorialNote """C (RG I);
K (RG IV, RG VI, RG VII, RG VIII);
Collect. (RG V)"""^^xsd:string .

:Kommendatar a owl:Class ;
    rdfs:label "Kommendatar"@de ;
    :stringInRGX "commendatarius"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Kommendatar (commendatarius) ist eine geistliche oder weltliche Person, die ein kirchliches Benefizium oder eine kirchliche Einrichtung in commendam innehat, daraus Einkünfte bezieht und gegebenenfalls äußere Verwaltungs- oder Jurisdiktionsbefugnisse ausübt, ohne notwendig regulärer Vorsteher der Einrichtung zu sein oder ihre innere Disziplin zu leiten. Vgl. Mittellateinisches Wörterbuch II, Sp. 942; Catholic Encyclopedia, „Commendatory abbot“; RG IX 02427."@de ;
    skos:editorialNote "Nicht mit commendator (Komtur) zu verwechseln."@de ;
    skos:example "RG II 04144: Johannes aep. Gneznen. commendatarius mon. cuiusdam Quinqueeccl. dioc.: oblig. p. Vincentium Angelini Welucii vic. in eccl. s. Crucis Wratislav. 16 mai. 1401 O 57 61."@la,
        "RG II 09290: Matheus tit. s. Ciriaci in Termis presb. card. d. Wormat. commendatarius eccl. Wormat. oblig. p. m. Arnoldi Arnoldi can. eccl. s. Martini Wormat. negotiorum gestoris 10 oct. 1408 OS 11."@la,
        "RG IV 01739: Conradus Ekk (Eck) presb. Ratisbon. de (Ludovico Bavarie duce pro cap. supplic. ) surrog. ad iura Ulrici olim ep. Verden. nunc Seccov. qui tamquam commendatarius sup. par. eccl. s. Georgii al. s. Martini in Amburg Ratisbon. dioc. litig. contra Conradum Auffsez, n. o. capella b. v. in colleg. eccl. b. v. Veteriscapelle Ratisbon., primariis precibus regis Romanorum ad coll. aep. Salzeburg. 16 dec. 1417 S 106 213v."@la,
        "RG IV 02377: Dominicus de Capranica (Crapanica, D. Nicolai de C.) cler. Rom. commendatarius et administrator scolastr. eccl. Meten.: constituit procur. ad transferendum d. scolastr. Meten. in Zaninum Fabri de Ours dioc. Leod. cler. fam. suum 30 aug. 1430 DC 12 18r."@la,
        "RG IX 01472: Georgius el. Meten. commendatarius prioratus ut supra: solv. 75 fl. adc. pro annat. p. manus d. Nicolai &nbsp; 18. apr. 1466 &nbsp; FC I 1126 209r , IE 465 35v, IE 466 36v &nbsp;."@la,
        "RG IX 01697: God(e)fridus (Giuffredus) abb. [mon.] s. Clementis [in Iborch] o.s. Ben. Osnaburg. [dioc.] el. ep. Tricalen. mon. s. Clementis in Yborch o.s. Ben. Osnaburg. dioc. commendatarius: obtulit p. Johannem Belholt dec. colleg. eccl. s. Mauritii e.m. Monast. procur. ( vig. instr. p. mag. Arnoldum Grundick cler. Osnaburg. dioc. ap. et imperiali auct. not. s.d. 3. oct. 70 subscripti) pro commun. serv. d. mon. ratione commendationis p. bullas s.d. 13. febr. 71 fact. 50 fl. adc. presentibus Matheo Sass cam. ap. not. et al. &nbsp; 26. apr. 1471 &nbsp; OC 9 205r, OS 84 136v &nbsp;."@la,
        "RG IX 02427: Jacobus Vamberghen presb. Lubic., elemosinarius seu commendatarius elemosinarie sive commende sub invocatione ss. Jacobi, Valentini et Cristofori ad quoddam alt. versus scolam disciplinatorum in par. eccl. s. Jacobi Lubic. (14 m. monete Lubic. = 7 fl. adc. ) de disp. ad aliud benef. et de n. resid. 11. aug. 1466 S 599 13vss, ( exped. 10. ian. 67 ) L 646 186rs."@la,
        "RG V 00872: Bremen Baldewinus [de Wenden] aep. Bremen. et Hermannus Wersbe sen., Johannes Hellingstede, Hugo de Schagen, Theodericus Borsen, Johannes Rode et Theodericus Bollcer can. et capit. eccl. Bremen. necnon Doneldeus Duckelis commendatarius domus s. Spiritus hosp. b. Marie Theoton. Jerusalem. ac commun. et offic. civit. Bremen.: committ. ep. Verden. ut terminet causam contra Henricum Nigeland diac. Bremen. dioc. et procur. penitentiarie propter crimina arrestatum (primum in R. cur. contra d. H. decisam) 8. oct. 1440 L 375 249vss."@la,
        "RG VI 05066: Rodulphus [de Diepholt] ep. Traiect. commendatarius Osnaburg.: solv. 1 serv. min. (28 fl. ) oct. 1454 SM 3 111v."@la,
        "RG VII 00731: Gerardus iun. ex Reni com. cler. Trever. dioc. de com. et bar. gen. ex utr. par. de disp. ut certam par. eccl. (quam Jacobus aep. Trever. commendatarius resign. proponit) recip. val., n. o. def. et. (17 an. ) 22 apr. 1456 S 490 22rs."@la .

:Kommende a owl:NamedIndividual ;
    rdfs:label "Kommende"@de ;
    skos:definition "„Kommende“ bezeichnet als Individual des Pfründenstatus Inhabungsmodus die nicht reguläre Inhabung einer geistlichen Pfründe in commendam, bei der die Pfründe einer Person ohne Verpflichtung zur regulären persönlichen Amtsausübung übertragen ist. Vgl. G. Michels, „Kommende“, in: LexMA 5, Sp. 1278–1279."@de ;
    skos:editorialNote "Dieses Individual ist von „Kommende“ als Verwaltungseinheit eines Ritterordens zu unterscheiden. Dort bezeichnet „Kommende“ die unterste selbständige Verwaltungseinheit eines Ritterordens."@de .

:Kommende_Ritterorden a owl:Class ;
    rdfs:label "Kommende Ritterorden"@de ;
    :stringInRGX "commenda"@la ;
    rdfs:subClassOf :Religioese_Gemeinschaft ;
    skos:definition "Eine Kommende ist bei den Ritterorden die unterste selbständige Verwaltungseinheit, die von einem Komtur bzw. Kommendator geleitet wurde und eine oder mehrere Burgen umfassen konnte. Beim Deutschen Orden konnten mehrere Kommenden zu einer Ballei unter Leitung eines Landkomturs zusammengefasst sein; in Preußen und Livland entsprach ihr die Komturei. Vgl. G. Michels, „Kommende“, in: LexMA 5, Sp. 1278–1279."@de ;
    skos:example "RG IV 01692: Conradus Conhouer (Konhofer) aud. cap. pape: de conf. can. et preb. Patav. et Ratisbon. ac par. eccl. in Galkbeis Patav. dioc., n. o. commenda mon. s. crucis e. m. Eistet., lite sup. decan. Patav. ac can. et preb. et celeraria August. 7 febr. 1418 S 109 215r."@la .

:Kommission a owl:Class ;
    rdfs:label "Kommission"@de,
        "commissio"@la ;
    :stringInRG "de commiss."@la,
        "de committ."@la ;
    rdfs:subClassOf :Beauftragung,
        :Gnadenerweis ;
    skos:definition "Eine Kommission ist im RG-Kontext ein als Gnadenerweis erbetener päpstlicher Auftrag, durch den ein konkreter Rechtsakt, ein Rechtsgeschäft oder ein Verfahren einem oder mehreren Beauftragten zur Prüfung, Entscheidung oder Durchführung übertragen wird."@de ;
    skos:editorialNote """Die Klasse erfasst Fälle, in denen de committ. oder de commiss. den Bittgegenstand bildet, also die Bitte um päpstliche Kommittierung einer Sache. Davon abzugrenzen sind bloße Erwähnungen von committ. im Regest, die nur darauf hinweisen, dass eine Sache übergeben oder übertragen wurde, ohne selbst den Gnadenerweis zu bezeichnen. Ebenfalls abzugrenzen sind spezifischere Auftragsformen wie mandatum, de advoc. als Anwaltsauftrag und deputatio.

Bezieht sich auf Objekte:
- Rechtsstreit

Bezieht sich auf Gnaden:
- Dispens"""@de ;
    skos:example "RG V 00097: Albertinus (Albertus) Boqueti ( al. Laurencii) cler. Meten. dioc. de commiss. priv. Poncelleti de Villari can. et preb. eccl. Meten. (24 l. T. p. ) ob adhes. concil. Basil. post transl. et de prov. ipsi A. B. de eis 7. mart. 1446 S 409 189rs."@la,
        "RG VII 00161: Aquen., regale op. Aquen. Dec. etc. eccl. b. Marie Leod. dioc. : de committ. in partibus unionem perp. vicar. par. eccl. in Sinzich Colon. dioc. (10 m. arg. ) vacat. p. resign. Engelberti Windenrode vic. 14 iun. 1455 S 482 12rss."@la .

:Komtur a owl:Class ;
    rdfs:label "Komtur"@de,
        "commendator"@la ;
    :stringInRGX "commendator"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Komtur ist der Inhaber des Leitungsamtes einer Komturei, einer Niederlassung eines Ritterordens."@de ;
    skos:editorialNote "Nicht mit Kommendatar zu verwechseln."@la ;
    skos:example "RG III 00667: Fredericus com. de Czolrn magnus commendator hosp. b. Marie Theutonicorum Jerusal. de ante diem 14 mart. 1413 L 160 222v."@la .

:Konsistorialadvokat a owl:Class ;
    rdfs:label "Konsistorialadvokat"@de ;
    :stringInRGX "advocatus consistorialis"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Konsistorialadvokat ist ein an der römischen Kurie tätiger Advokat, der in kirchlichen Rechtssachen als Prozessvertreter oder Rechtsbeistand wirkte. Sein Aufgabenbereich wurde für die kuriale Praxis besonders durch die Bulle Decens et necessarium Benedikts XII. von 1340 grundsätzlich geregelt und später durch Gregor XI., Martin V. und Leo X. ergänzt. Vgl. U. Mosiek, „Advokat“, in: LexMA 1, Sp. 171–172."@de ;
    skos:example "RG V 00426: Antonius de Rozellis utr. iur. doct., advocatus consistorialis, missus ad [Sigismundum] R.R. pro negotiis pape assign. 25 fl. pro expensis 7. apr. 33 M 826 76v, assign. 20 fl. pro expensis itineris ad d. regem [cf. RTA X p. 715 n. 3] 28. apr. 1433 M 826 81r."@la .

:Konstitution a owl:Class ;
    rdfs:label "Konstitution"@de ;
    :stringInRG "constit."@la ;
    :stringInRGX "constitutio"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"In Anlehnung an die römisch-ksl. Gesetzgebung wird K. seit dem MA häufiger z. Bez. v. Gesetzen der Allg. Konzilien […], des Papstes od. seiner Behörden verwendet. […])\" (Lothar Wächter, \"Konstitution, II. Kirchenrechtlich\", in: LThK 6, Sp. 322f.)."@de ;
    skos:example "cassatio constitutionum: RG III 00284: Argent. eccl.: cass. certorum constit. de usu almucciorum in aliis eccl. colleg. Argent. dioc. 19 mart. 15 L 181 172. eccl. s. Thome: conserv. 7 oct. 1412 L 160 133v."@la .

:Konzil a owl:Class ;
    rdfs:label "Konzil"@de ;
    :stringInRGX "concilium"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Kirchliche Versammlung; Individuum der Klasse wäre z.B. Konzil von Basel"@de ;
    skos:example "RG IV 00458: Andreas (Lascharii) el. Poznan. salv. cond. ad concilium Papien. 23 mart. 1423 V 354 202v."@la .

:Konzileinberufung a owl:Class ;
    rdfs:label "Konzileinberufung"@de ;
    :stringInRGX "conc. convocare"@la,
        "convocare concilium"@la,
        "convocatio concilii"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Konzileinberufung bezeichnet den genehmigten Vorgang, durch den eine zuständige kirchliche Autorität zur Versammlung eines Konzils oder einer Synode innerhalb eines bestimmten kirchlichen Zuständigkeitsbereichs aufruft und diese leitet oder leiten lässt."@de ;
    skos:example "RG IV 04092: Henninghus Scharpembergh m. convocare concilium provinciale infra limites terre Prussie ex dioc. Culm. Pomezan. Warm. et Sambien. alioquin datur licentia convocandi et presidendi hac vice dumtaxat ep. Warm. 16 iun. 1426 L 263 52."@la .

:Kopf a owl:Class ;
    rdfs:label "Kopf"@de ;
    rdfs:subClassOf :RG-Strukturelement ;
    skos:definition "Der Kopf einer Petentenvita enthält Angaben zur Person bzw. Personengruppe, um die es in den Regesten primär geht. Nur selten finden sich hier Ereignisse und wenn, dann nur nachgeordnete (vgl. Object Properties: \"ist zentrales Ereignis in\" und \"ist nachgeordnetes Ereignis in\")."@de .

:Korrektor a owl:Class ;
    rdfs:label "Korrektor"@de ;
    :stringInRG "correct."@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Korrektor ist ein kurialer Bediensteter, der päpstliche Briefe vor ihrer Ausfertigung beziehungsweise Aushändigung an den Petenten überprüfte und festgestellte Fehler korrigierte. Vgl. Brigide Schwarz, „Der corrector litterarum apostolicarum. Entwicklung des Korrektorenamtes der päpstlichen Kanzlei von Innozenz III. bis Martin V.“, in: QFIAB 54, 1974, S. 122–191."@de ;
    skos:editorialNote "Die Abkürzung correct. kann kontextabhängig entweder auf den Gnadenerweis der reformatio, also die Anpassung eines päpstlichen Briefes, oder auf das kuriale Amt des Korrektors verweisen."@de ;
    skos:example "RG V 00377: Anselmus Fabri de Breda Anselmus Fabri de Breda not. pape et litt. ap. correct. et refer., qui instituit capn. perp. in eccl. b. Marie Antwerpien. Camerac. dioc. et dotavit eam quadam confraternitate: lic. elig. confess. pro 25 confratribus 28. ian. 1447 L 431 293vs."@la .

:Kreuzherren a owl:Class ;
    rdfs:label "Kreuzherren"@de ;
    :stringInRG "cruciferorum c. stella"@la,
        "o. cruciferorum"@la,
        "ord. cruciferorum"@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Kreuzherren sind ein religiöser Orden. \"Die Kreuzherren vom Heiligen Kreuz waren nach der Augustinusregel lebende Regularkanoniker und wurden in der ersten Hälfte des 13. Jahrhunderts unter anderem durch den Kanoniker Theodorus von Celles in Huy gegründet. 1248 wurden der Orden von Papst Innozenz IV. offiziell bestätigt. Die Kreuzherren vom Heiligen Kreuz verbreiteten sich vor allem in den Niederlanden, dem Westen des Reichs, Frankreich und England.\" (https://database.factgrid.de/wiki/Item:Q640741)"@de .

:Krypta a owl:Class ;
    rdfs:label "Krypta"@de ;
    :stringInRGX "cripta"@la,
        "crypta"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Unterirdischer Raum in einer Kirche."@de ;
    skos:example "RG V 00224: Ancelinus Rollis presb. Spiren. dioc. de par. eccl. in Ossenfurt Herbip. dioc. (9 m. arg. ) vac. p.o. Gerlaci de Twiste; n.o. alt. ss. Mathie et Mathei in cripta eccl. Spiren. (7 m. arg. ) et alt. s. Michaelis in capel. b. Marie Bruxellen. Spiren. dioc. (7 m. arg. ) 12. iul. 1432 S 278 170v."@la .

:Kubikular a owl:Class ;
    rdfs:label "Kubikular"@de ;
    :stringInRGX "cubicularius pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Kubikular ist ein päpstlicher Hofbeamter in unmittelbarer Nähe des Papstes, der zeremonielle und liturgische Dienste versah und für Hausgegenstände, Kleidung und liturgische Geräte des Papstes und seiner engsten Umgebung zuständig war. Seit dem 14. Jahrhundert konnten Kubikulare als päpstliche Vertrauensleute auch Aufgaben im Urkunden- und Supplikenwesen übernehmen; neben diensttuenden Kubikularen gab es Titelkubikulare. Vgl. Michael Kunzler, „Cubicularius“, in: Lexikon für Theologie und Kirche, 3. Aufl., Bd. 2, 1994, Sp. 1355."@de ;
    skos:example "Arnoldus de Merode can. Leod. cubicularius pape de bar. gen. coll. c. decan. eccl. s. Servatii Traiect . Leod. dioc. (15 m. arg. ) vac. p. o. Johannis de Novolapide s. e. p. d. eccl. n. o. can. et preb. eccl. Leod. ac eccl. b. Marie Aquen . Leod. dioc. ( omn. 30) 14. iun. 47 L 444 1r-2v, l. b. iul. 1447 T 6 184r."@la .

:Kurialer_Siegelbewahrer a owl:Class ;
    rdfs:label "Kurialer Siegelbewahrer"@de ;
    :stringInRGX "custos sigilli auditoris curie camere"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Siegelbewahrer an der päpstlichen Kurie ist ein kurialer Amtsträger oder Bediensteter, dem die Verwahrung beziehungsweise der Gebrauch eines päpstlichen oder kurialen Siegels anvertraut war."@de ;
    skos:example "RG IV 06466: Johannes (de) Bettynhusen (Bettenhusen, Bettynchusen, Beyttenhusen; de Suntra) cler. Magunt. sigillifer vel custos sigilli auditoris curie camere 3 aug. 1430 DC 13 122."@la .

:Kuriensekretaer a owl:Class ;
    rdfs:label "Kuriensekretär"@de ;
    :stringInRG "secr."@la ;
    :stringInRGX "secretarius"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Kuriensekretär ist ein päpstlicher Sekretär, der seit der Mitte des 14. Jahrhunderts aus dem Kreis vertrauenswürdiger Abbreviatoren und Skriptoren hervorging und besonders geheimzuhaltende päpstliche Schreiben expedierte. Zu seinen Aufgaben gehörten insbesondere die Ausfertigung von litterae clausae, Sekretbriefen und Breven sowie die Führung eigener Register; sein Kanzleivermerk bestand in der Unterschrift rechts unter der Plica beziehungsweise rechts unter dem Text. Durch übermäßige Verleihung wurde das Amt zunehmend zur Ehrenstelle, während die tatsächliche Arbeit zunächst wenigen secretarii participantes und später dem secretarius domesticus beziehungsweise secretarius secretus oblag. Vgl. Th. Frenz, „Sekretär“, in: LexMA 7, Sp. 1723–1724."@de ;
    skos:editorialNote "Die Bezeichnungen secr. und secretarius sind kontextabhängig zu prüfen, da sie den Kuriensekretär, etwa in Verbindungen wie secr. pape, oder andere Sekretäre bezeichnen können, etwa Sekretäre von Königen oder Bischöfen in Verbindungen wie secr. regis. Vgl. Weltliches Amt."@de ;
    skos:example "RG I 01491: Hugo de Arena secretarius et abbreviator pape de par. eccl. de Waudrichen Traiect. dioc. S 61 70."@la,
        "RG V 00672: Basilea oratores et nuntii, presidentes in concilio: Cristoforus Garatonus secr. pape missus Basileam: assign. 100 fl. pro expensis 27. febr. 1435 M 828 21v."@la .

:Kurienskriptor a owl:Class ;
    rdfs:label "Kurienskriptor"@de ;
    :stringInRG "litt. ap. script."@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Kurienskriptor ist ein an der päpstlichen Kurie tätiger Schreiber. Im engeren Sinn bezeichnet der Begriff die seit Innozenz III. als eigene Gruppe fassbaren scriptores apostolici, die von den Notaren unterschieden waren und Papsturkunden unter dem Bleisiegel eigenhändig reinschrieben; sie konnten sich nur durch andere Skriptoren vertreten lassen. Am 7. Juli 1445 fasste Eugen IV. die bereits zuvor kollegähnlich organisierten scriptores apostolici zu einem Vakabilistenkolleg zusammen; die Sollzahl betrug 101, wurde jedoch häufig überschritten. Weitere kuriale Skriptoren waren die Schreiber im Bullenregister, die Schreiber im Supplikenregister und der scriptor de curia. Vgl. Th. Frenz, „Skriptor“, in: LexMA 7, Sp. 1991–1992."@de ;
    skos:editorialNote "Die Bezeichnungen script. und scriptor sind kontextabhängig zu prüfen, da sie sowohl einen Kurienskriptor als auch einen weltlichen Skriptor bezeichnen können."@la .

:Kursor a owl:Class ;
    rdfs:label "Kursor"@de ;
    :stringInRGX "cursor"@la,
        "cursor in negotiis pape"@la,
        "cursor pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Kursor ist ein kurialer Bediensteter mit Botenaufgaben, der insbesondere wichtige päpstliche Urkunden überbrachte oder öffentlich anschlug, damit sie der Öffentlichkeit bekannt wurden. Auf der Rückseite solcher Urkunden konnte vermerkt werden, wann und wo die Urkunde in Rom ausgehängt wurde; für gewöhnliche Bittsteller wurden Urkunden dagegen in der Regel von diesen selbst oder ihrem Prokurator abgeholt. Kursoren sind auch für besondere Transport- oder Beschaffungsaufgaben belegt; seit 1439 betrug ihre Sollzahl 19, wurde aber zeitweise deutlich überschritten. Vgl. Th. Frenz, „cursor“, in: Papstdiplomatik 7/54–55; Brigide Schwarz, „Im Auftrag des Papstes. Die päpstlichen Kursoren von ca. 1200 bis 1470“, in: Päpste, Pilger, Pönitentiarie, 2004, S. 49–71; Brigide Schwarz, „Die Statuten der päpstlichen Kursoren von ca. 1470“, in: RQ 100, 2005, S. 51–96."@de ;
    skos:example "RG V 00075: cursores missi ad A.: Squarcia cursor in negotiis pape ad A. destinatus: assign. ei 10 duc. Venetos 9. mart. 46 M 830 164r, 23. mart. 1446 IE 412 147v, IE 413 147v."@la,
        "RG V 00278: Andreas (Nicolai) (de) Margenberg (Mergenborg, Maremborg, Margenbrog) cler. Pomezan. dioc., cursor pape, qui vig. gr. expect. s.d. 24. apr. 31 par. eccl. in Wisensoen Salzeburg. dioc. assec. est, quam perdidit p. n. prom. de reval. d. gr. expect. et de gratis ubique 17. decb. 1435 S 316 192rs."@la .

:Kustos_im_Kloster a owl:Class ;
    rdfs:label "Kustos im Kloster"@de ;
    :stringInRGX "custos"@la ;
    rdfs:subClassOf :Klosteramt_Leitung ;
    skos:definition "Ein Kustos im Kloster ist ein Klosteramt, dessen Inhaber für die Aufsicht über bestimmte Räume, Güter oder liturgische Gegenstände des Klosters zuständig ist."@de ;
    skos:editorialNote "Verwechslungsgefahr besteht mit Thesaurar im Stift und Wächter als weltlichem Amt."@de ;
    skos:example "RG IV 07866: Johannes Hicmeysen (?) de Rummerskirchen (Rommerskirchen, Rummerskerkin) cler. Colon. custos eccl. mon. in Deytkirchen o. s. Ben. Colon. dioc. sup. qua litig. contra Johannem Carpentarii cler.: m. procedendi contra intrusos 8 aug. 1424 L 241 190."@la,
        "RG IV 10260: Lubic. custos custodie o. f. m. etc.: […]"@la,
        "RG IV 14443: Waltherus de Geroltzeck ex utr. de com. gen. custos et monach. mon. s. Petri in Wissenburg o. s. Ben. Spiren. dioc. de incorp. par. eccl. in Hoenstat Spiren. dioc. in d. custod. 17 oct. 1427 S 216 244."@la .

:Laie a owl:Class ;
    rdfs:label "Laie"@de ;
    :stringInRG "laic."@la ;
    :stringInRGX "laicus"@la ;
    rdfs:subClassOf :Kirchlicher_Stand ;
    skos:definition "Ein Laie ist eine Person, die keinen kirchlichen Weihegrad besitzt oder in der Überlieferung ausdrücklich als Laie bezeichnet wird."@de .

:Landgraf a owl:Class ;
    rdfs:label "Landgraf"@de ;
    :stringInRGX "lantgravius"@la ;
    rdfs:subClassOf :Graf ;
    skos:definition "Ein Landgraf ist ein weltlicher Herrschaftsträger, dessen Herrschaft als Hoheit über ein Land und nicht als Herrschaft auf Grundlage von Grundbesitz verstanden wird; der Titel ist seit 1130 belegt und gehört zu einer frühen Stufe des Aufbaus staatlicher öffentlicher Gewalt. Vgl. K. Blaschke, „Landgraf, -grafschaft“, in: LexMA 5, Sp. 1662–1663."@de ;
    skos:example "RG VI 03965: Leopoldus lantgravius in Lewtenberg et com. in Hals Ratisbon. dioc. de alt. port. ac de missa in loc. interd. 30. apr. 1449 S 436 162r."@la .

:Lateranregister_I a owl:Class ;
    rdfs:label "Lateranregister (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string,
        "RG III"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "L"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Registri Lateranensi"^^xsd:string,
        "Archivio Segreto Vaticano, Registra Lateranensia"@la,
        "Registra Lateranensia"@la ;
    skos:definition """Lateranregister bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Benannt nach ihrem einstigen Aufbewahrungsort im Lateranpalast, umfassen diese Kanzleiregister vornehmlich Gratial- und Justizsachen; sie beinhalten somit wichtige Dokumente zu Benefizien, Dispensen und Ablassbriefen. (Fink 1943 S. 35 f.)"""@de .

:Lektor a owl:NamedIndividual ;
    rdfs:label "Lektor"@de ;
    skos:definition "\"I. Liturgisch: Bereits im 2. Jh. erwähnt Justinos (1 apol. 67, 4) den Dienst des Vorlesers […], ohne darauf hinzuweisen, wie dieser in seine Aufgabe eingeführt wird. Angaben z. Art der Übertragung des liturg. Dienstes des L. finden sich erst in der aus dem beginnenden 3. Jh. stammenden Traditio apostolica. Dort heißt es, daß der L. eingesetzt wird, indem ihm der Bf. das Buch überreicht, ihm jedoch nicht die Hände auflegt (Hipp. trad. apost. 11). Das Amt des L. war der chr. Kirche aus der synagogalen Trad. vertraut. Auch wurde eine Differenzierung der Funktionen im chr. Gottesdienst durch die zunehmende Sacerdotalisierung gefördert. Der L.-Dienst war in dieser Phase eindeutig ein Laiendienst. Bald wurde im Lektorat auch eine seit dem 6. Jh. unerläßl. Stufe der Bewährung auf dem Weg zu höheren Ämtern gesehen. […] Seit dem 10. Jh. ist das Amt des L. im Rahmen der niederen Weihen (\"Minores\") nur noch eine Durchgangsstufe ohne bedeutende Funktion auf dem Weg z. Presbyterat. […]\"(Monika Selle, \"Lektor, Lektorin\", in: Lexikon für Theologie und Kirche, Band 6, 3. Auflage, 1997, Sp. 806)."@de ;
    skos:editorialNote "Achtung: In dieser Bedeutung kommt lect. oder lector im RG selten vor; meist handelt es sich um den Lektor_Ordensschule oder in RG-Band 2 um die Verlesung (lectio)."@de .

:Lektor_Ordensschule a owl:Class ;
    rdfs:label "Lektor Ordensschule"@de ;
    :stringInRG "lect."@la ;
    :stringInRGX "lector"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Lektor ist ein ordensinterner Dozent für die philosophisch-theologische Bildung von Ordensbrüdern. Das Amt entwickelte sich in mittelalterlichen Bettelorden aus dem Dienst der lectio, also der Lesung und Kommentierung der Heiligen Schrift sowie maßgebender philosophischer und theologischer Texte, und setzte einen ordensinternen Lehrauftrag durch die Ordensoberen voraus. Vgl. Johannes Schlageter, „Lektor, Lektorin“, in: Lexikon für Theologie und Kirche, 3. Aufl., Bd. 6, 1997, Sp. 806f."@de ;
    skos:editorialNote "Die Abkürzung lect. für Lektor Ordensschule ist von lect. für den Inhaber der zweiten niederen Weihe, den liturgischen Lektor, sowie von lect. im Sinne von lectio beziehungsweise Verlesung zu unterscheiden."@de ;
    skos:example "RG V 00940:  Caspar Melchioris fr. Caspar Melchioris lector o. pred. Constant. dioc., cap. Alberti ducis Austrie ( d. A. et Sigismundo Austrie, Stirie, Carinthie et Carniole ducibus et com. Tirolis supplic. ) de disp. ut quamcumque par. eccl. de iure patron. d. ducum acc. val. 16. iul. 1446 S 412 218v."@la,
        "RG VI 00642: Gaspar Melchioris lect. o. Prem. cap. Alberti ducis Austrie supplic. d. duce disp. recip. benef. eccles. 5. mai. 1452 V 400 165rs."@la .

:Libri_Officialium_I a owl:Class ;
    rdfs:label "Libri Officialium (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string,
        "RG V"^^xsd:string ;
    :stringInRG "LO"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Ufficiali camerali"^^xsd:string,
        "Archivio di Stato di Roma, Fondo Camerale I, Libri Officialium"@la ;
    skos:definition """Libri Officialium bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Bände beinhalten Niederschriften über die Vereidigung zahlreicher Amtsträger (darunter Kubikulare, Kammer- und Kanzleipersonal, Protonotare, Rota-Auditoren, Kapellsänger sowie Wach- und Palastpersonal). Die Serie deckt den Zeitraum von Beginn bis Ende des Pontifikats Eugens IV. (1431–1447) ab, wobei der mittlere Band heute als verloren gilt. (RG V S. LXXXVII)"""@de ;
    skos:editorialNote """LO 1 = Cod. Vat. Lat. 8502. bei RG IV
LO 2 = Röm. Staatsarchiv, liber officialium 1417—14 bei RG IV
Hier unterscheidet das RG IV zwischen dem Vatikanischen Archiv und dem Römischen Staatsarchiv. RG-Online hat diese Einteilung übernommen, für das Projekt ist sie jedoch irrelevant und wird deshalb nicht berücksichtigt."""^^xsd:string .

:Lizenziat a owl:Class ;
    rdfs:label "Lizenziat"@de ;
    :stringInRG "lic."@la,
        "licent."@la ;
    :stringInRGX "licentiatus"@la ;
    rdfs:subClassOf :Akademischer_Grad ;
    skos:definition "Das Lizenziat ist ein universitärer Grad, der aus der kirchlich verliehenen Lehrerlaubnis (licentia docendi) hervorging und dem Kandidaten nach öffentlichem Examen, Nachweis ordnungsgemäßer Studien und persönlicher Würdigkeit verliehen wurde. Es bezeichnete zunächst die Anerkennung eines erfolgreich abgeschlossenen Studiums und wurde später zu einer Etappe im hierarchisierten Gradsystem zwischen Bakkalaureat und Magister- bzw. Doktorgrad. Vgl. J. Verger, „Licentia“, in: LexMA 5, Sp. 1957–1958."@de ;
    skos:editorialNote "Achtung: Im RG-Kontext besteht Verwechslungsgefahr zwischen Lizenziat (=Akademischer Grad) und Lizenz (=Gnadenerweis des Papstes)."@de ;
    skos:example "Lizenziat in Geisteswissenschaften:  lic. in art. (RG 3/1408)"@la,
        "Lizenziat in Medizin: lic. in med. (RG 2/1403)"@la,
        "Lizenziat in Theologie: lic. in theol.  (RG 2/159)"@la,
        "Lizenziat in beiden Rechten: utr. iur. lic. (RG 6/1981)"@la,
        "Lizenziat in kanonischem Recht: lic. in decr, in iure can. lic. (RG 3/15)"@la,
        "Lizenziat in weltlichem Recht: licent. in leg. (RG 5/6440)"@la .

:Magdalenerinnen a owl:Class ;
    rdfs:label "Magdalenerinnen"@de ;
    :stringInRGX "b. Marie Magd. de penitentia"@la,
        "b. Marie Magdalene"@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Magdalenerinnen sind ein religiöser Orden. \"Die Magdalenerinnen sind ein Frauenorden, der aus der Bußbewegung des 13. Jahrhunderts hervorging und angeblich unsittlich lebende Frauen zu Buße und christlichem Lebenswandel führen wollte. Als Gründer der Magdalenerinnen gilt Rudolf von Worms, der in den 1220er Jahren in Worms das erste Kloster dieses Ordens gründete. Nach der Bestätigung 1227 durch Gregor IX. kam es zu weiteren Klostergründungen unter der Benediktregel. 1232 verpflichtete derselbe die Klöster auf die Augustinusregel und die Statuten der Dominikanerinnen von S. Sisto in Rom. Die größte Ausbreitung des Ordens der Magdalenerinnen fand im 13. Jahrhundert statt; schnell traten freiwillig büßende Frauen in den Orden ein und er glich mehr und mehr einem traditionellen Frauenorden. Die Reformation beschleunigte den Auflösungsprozess, der durch die Säkularisation abgeschlossen wurde. Lediglich Kloster Lauban in Niederschlesien blieb bestehen.\" (https://database.factgrid.de/wiki/Item:Q1195084)"@de ;
    skos:example "RG 2/3877: in eccl. mon. b. Marie Magd. de penitentia e. m. Hildesem. o. s. Aug."@la,
        "RG 4/3452: n. o. alt. s. Andree in mon. b. Marie Magdalene Magdeburg."@la .

:Magister a owl:Class ;
    rdfs:label "Magister"@de ;
    :stringInRG "mag."@la ;
    :stringInRGX "gradus magisterii"@la ;
    rdfs:subClassOf :Akademischer_Grad ;
    skos:definition "Der Magister ist ein akademischer Grad, der im universitären Kontext von einem Lizentiaten mit der Aufnahme in die Korporation der Lehrenden erlangt wurde. Seit dem 12. Jahrhundert konnte magister außerdem einen Leiter oder Lehrer einer Schule sowie einen Absolventen höherer Studien bezeichnen; seit dem 13. Jahrhundert wurde der Begriff teilweise synonym mit doctor verwendet, wobei seine Bedeutung nach Region und Fach variierte. Vgl. J. Verger, „Magister universitatis“, in: LexMA 6, Sp. 91."@de ;
    skos:editorialNote """Achtung: Manchmal taucht die Bezeichnung Magister (mag.) im RG als Teil einer Amtsbezeichung (magister gener.; mag. hostiariorum) auf, ohne dass es sich um einen akademischen Grad handelt.

Im RG scheint es keinen Magister im Studienfach Recht zu geben."""@de ;
    skos:example "Magister in Geisteswissenschaften: mag. in art. (RG 2/141)"@la,
        "Magister in Medizin: mag. in med. (RG 4/113)"@la,
        "Magister in Theologie: mag. in theol.  (RG 4/830)"@la .

:Mandat a owl:Class ;
    rdfs:label "Mandat"@de ;
    :stringInRG "m."@la ;
    rdfs:subClassOf :Beauftragung,
        :Expeditionsmodalitaet ;
    skos:definition "Ein Mandat ist ein Zusatz im RG-Text, der anzeigt, dass ein näher bestimmter Rechtsakt nicht unmittelbar durch den Bittsteller, sondern durch eine vor Ort handelnde Person, insbesondere einen Exekutor, ausgeführt werden soll; der entsprechende Brief ist an diese Person und nicht an den Bittsteller adressiert."@de ;
    skos:editorialNote "Der Name des Exekutors steht im RG teilweise dahinter in Klammern."@de ;
    skos:example "RG II 07282: […] cass. m. de reformatione conventus Hervord. d. o. Paderburn. dioc. […]"@la .

:Mandata_I a owl:Class ;
    rdfs:label "Mandata (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string ;
    :stringInRG "M"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Mandata (Rom. Staatsarchiv)"^^xsd:string,
        "Archivio di Stato di Roma, Fondo Camerale I, Mandati"@la ;
    skos:definition """Mandati bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Serie enthält Abschriften von Zahlungsanweisungen des Kämmerers an den Thesaurar (Schatzmeister) und den Depositar (jene Bankiers, bei denen die päpstliche Kammer den Großteil ihrer Barmittel deponierte) der Kammer bzw. deren Stellvertreter. (RG VIII S. XLII f.)"""@de .

:Mark a owl:Class ;
    rdfs:label "Mark"@de ;
    :stringInRG "m. arg."@la,
        "marc."@la,
        "marc. de cam."@la ;
    rdfs:subClassOf :Waehrung ;
    skos:definition "Eine Mark ist eine im RG vorkommende Währungseinheit, die als Recheneinheit für Geldbeträge verwendet wurde und je nach regionalem Münzsystem unterschiedlich in Schillinge, Denare oder andere Münzeinheiten umgerechnet werden konnte. Vgl. H. Witthöft, „Mark“, in: LexMA 6, Sp. 296–297."@de ;
    skos:example "RG VII 00079: Alexander de Mondenheym cler. Wormat. dioc. fam. ap. vig. gr. expect. par. eccl. in Peffelkhem Wormat. dioc. (2 marc. ) assec.: de restit. proc. ad quodcumque benef. 19 nov. 1457 S 505 130rs."@la .

:Markgraf_von_Baden a owl:Class ;
    rdfs:label "Markgraf von Baden"@de ;
    :stringInRGX "marchio Baden."@la,
        "marchio de Baden"@la ;
    rdfs:subClassOf :Markgraf ;
    skos:definition "Ein Markgraf von Baden ist ein Markgraf, dessen Herrschaftstitel auf die Markgrafschaft Baden bezogen ist."@de ;
    skos:example "RG I 00218: Bernardus marchio de Baden m. Johanni de Basilea, ep. Lomberien. et officiali Constant., ut solvant matrimonium inter dictum B. et Margaretham de Hohenberch impedimento consang. et affin. n. o. contractum 29 dec. 1391 V 302 1 A 269 359."@la .

:Markgraf_von_Brandenburg a owl:Class ;
    rdfs:label "Markgraf von Brandenburg"@de ;
    :stringInRGX "marchio Brandenburg."@la ;
    rdfs:subClassOf :Markgraf ;
    skos:definition "Ein Markgraf von Brandenburg ist ein Markgraf, dessen Herrschaftstitel auf die Markgrafschaft Brandenburg bezogen ist."@de ;
    skos:example "RG IV 02766: Erhardus Wagner presb. Ratisbon. de (Friderico march. Brandenburg. pro cap. supplic. ) declaratione quod ipsi Erhardo provisum est de can. et preb. eccl. s. Gumperti Onelspacen. Herbip. dioc. et non Chutoni Johannis cler. Roskild. necnon s. Johannis in Haug e. m. Herbip. 5 dec. 1417 S 110 223v."@la,
        "RG V 00099: Albertus [Achilles] marchio Brandenburg. (et burggravius Nurenbergen.) de alt. port., locis interd. et lic. elig. confess. 7. iul. 1436 S 324 208v."@la .

:Markgraf_von_Crotone a owl:Class ;
    rdfs:label "Markgraf von Crotone"@de ;
    :stringInRGX "marchio Crotonii"@la ;
    rdfs:subClassOf :Markgraf ;
    skos:definition "Ein Markgraf von Crotone ist ein Markgraf bzw. marchese, dessen Herrschaftstitel auf Crotone in Kalabrien bezogen ist."@de ;
    skos:example "RG III 01662: Nicolaus marchio Crotonii consanguineus pape, nuntius ad partes Ital. Polon. Alamanie Prusie et Littwanie destin. salc. cond. 31 dec. 1411 V 343 211."@la .

:Markgraf_von_Maehren a owl:Class ;
    rdfs:label "Markgraf von Mähren"@de ;
    :stringInRGX "Moravie marchio"@la,
        "marchio Moravie"@la ;
    rdfs:subClassOf :Markgraf ;
    skos:definition "Ein Markgraf von Mähren ist ein Markgraf, dessen Herrschaftstitel auf die Markgrafschaft Mähren bezogen ist."@de ;
    skos:example "RG V 00156: Albertus R.R. Albertus (dux Austrie et marchio Moravie) [deinde Romanorum rex] dux Austrie et marchio Moravie et nob. mul. Elizabeth ux. fit mentio in litt. ad imper. Grecorum [= Epp. pont. ad concil. Florentin. II, 217, p. 113ss] 23. sept. 1439 V 366 357rss."@la .

:Markgraf_von_Meissen a owl:Class ;
    rdfs:label "Markgraf von Meißen"@de ;
    :stringInRGX "Misnie marchio"@la,
        "marchio Misnen."@la ;
    rdfs:subClassOf :Markgraf ;
    skos:definition "Ein Markgraf von Meißen ist ein Markgraf, dessen Herrschaftstitel auf die Markgrafschaft Meißen bezogen ist."@de ;
    skos:example "RG II 00669: Balthasar Misnie marchio et Wilhelmus et Fredericus fratres m. conf. oppignorationem a Ludovico fratre contra Adolfum sup. eccl. Magunt. litig. de medietate castri in Saltza factam (20000 M. ei mutuaverunt) 19 mart. 1394 L 67 196."@la .

:Markgrafschaft_Baden a :Markgrafschaft,
        owl:NamedIndividual ;
    rdfs:label "Markgrafschaft Baden"@de ;
    skos:definition "Die Markgrafschaft Baden ist ein historisches, von einem Markgrafen beherrschtes Territorium im Raum Baden, im Gebiet des heutigen Baden-Württemberg."@de ;
    skos:editorialNote "Im RG wird „Markgrafschaft“ nicht durch einen eigenen String bezeichnet. Gebiete wie Brandenburg, Meißen, Mähren, Crotone oder Baden sind als Markgrafschaft zu taggen, wenn sie in Verbindung mit der Amtsbezeichnung marchio („Markgraf von“) auftreten; weitere belegte markgräfliche Gebiete sind entsprechend zu behandeln."@de .

:Markgrafschaft_Brandenburg a :Markgrafschaft,
        owl:NamedIndividual ;
    rdfs:label "Markgrafschaft Brandenburg"@de ;
    skos:definition "Die Markgrafschaft Brandenburg ist ein historisches Territorium des Heiligen Römischen Reiches, das von einem Markgrafen regiert wurde und im Gebiet des späteren Brandenburg lag."@de ;
    skos:editorialNote "Im RG wird „Markgrafschaft“ nicht durch einen eigenen String bezeichnet. Gebiete wie Brandenburg, Meißen, Mähren, Crotone oder Baden sind als Markgrafschaft zu taggen, wenn sie in Verbindung mit der Amtsbezeichnung marchio („Markgraf von“) auftreten; weitere belegte markgräfliche Gebiete sind entsprechend zu behandeln."@de .

:Markgrafschaft_Crotone a :Markgrafschaft,
        owl:NamedIndividual ;
    rdfs:label "Markgrafschaft Crotone"@de ;
    skos:definition "Die Markgrafschaft Crotone ist ein historisches, von einem Markgrafen beherrschtes Territorium um Crotone in Kalabrien, im Süden der italienischen Halbinsel."@de ;
    skos:editorialNote "Im RG wird „Markgrafschaft“ nicht durch einen eigenen String bezeichnet. Gebiete wie Brandenburg, Meißen, Mähren, Crotone oder Baden sind als Markgrafschaft zu taggen, wenn sie in Verbindung mit der Amtsbezeichnung marchio („Markgraf von“) auftreten; weitere belegte markgräfliche Gebiete sind entsprechend zu behandeln."@de .

:Markgrafschaft_Maehren a :Markgrafschaft,
        owl:NamedIndividual ;
    rdfs:label "Markgrafschaft Mähren"@de ;
    skos:definition "Die Markgrafschaft Mähren ist ein historisches, von einem Markgrafen beherrschtes Territorium in Mähren, im Osten des heutigen Tschechien."@de ;
    skos:editorialNote "Im RG wird „Markgrafschaft“ nicht durch einen eigenen String bezeichnet. Gebiete wie Brandenburg, Meißen, Mähren, Crotone oder Baden sind als Markgrafschaft zu taggen, wenn sie in Verbindung mit der Amtsbezeichnung marchio („Markgraf von“) auftreten; weitere belegte markgräfliche Gebiete sind entsprechend zu behandeln."@de .

:Markgrafschaft_Meissen a :Markgrafschaft,
        owl:NamedIndividual ;
    rdfs:label "Markgrafschaft Meißen"@de ;
    skos:definition "Die Markgrafschaft Meißen ist ein historisches, von einem Markgrafen beherrschtes Territorium im Raum Meißen, im Gebiet des heutigen Sachsen."@de ;
    skos:editorialNote "Im RG wird „Markgrafschaft“ nicht durch einen eigenen String bezeichnet. Gebiete wie Brandenburg, Meißen, Mähren, Crotone oder Baden sind als Markgrafschaft zu taggen, wenn sie in Verbindung mit der Amtsbezeichnung marchio („Markgraf von“) auftreten; weitere belegte markgräfliche Gebiete sind entsprechend zu behandeln."@de .

:Martin-Chabod_I a owl:Class ;
    rdfs:label "Martin-Chabod (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string ;
    :stringInRG "Martin-Chabod"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Paris ;
    skos:definition """Martin-Chabod bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist.

Diese Bände gehören zu den Annatenregistern. (RG VIII S. XLIII)

Bei den Fassungen von Martin-Chabot und Martin-Chabod handelt es sich aller Wahrscheinlichkeit nach um Varianten derselben Überlieferungstradition."""@de .

:Martin-Chabot_I a owl:Class ;
    rdfs:label "Martin-Chabot (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG V"^^xsd:string ;
    :stringInRG "Paris, Ob.An. 2"^^xsd:string,
        "Paris, Q. A. 1"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Paris ;
    skos:altLabel "Paris, Archives Nationales (AN)"^^xsd:string ;
    skos:definition """Martin-Chabot bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Bände gehören zu den Annatenregistern. (RG V S. LXXXIX f.)

Bei den Fassungen von Martin-Chabot und Martin-Chabod handelt es sich aller Wahrscheinlichkeit nach um Varianten derselben Überlieferungstradition."""@de ;
    skos:editorialNote "Laut RG V soll auch diese Fundstellenbezeichnung \"Martin-Chabot, Ob.An. 1 = Paris AN, L 24 A 1\" vorkommen. Aber die ist nicht auffindbar."^^xsd:string .

:Medizin a owl:Class ;
    rdfs:label "Medizin"@de ;
    :stringInRG "in med."@la ;
    rdfs:subClassOf :Studienfach ;
    skos:altLabel "in medicina"@la ;
    skos:definition "Medizin ist ein Studienfach, das sich mit der theoretischen und praktischen Lehre von Gesundheit, Krankheit, Diagnose und Heilbehandlung des menschlichen Körpers befasst."@de ;
    skos:example "RG 4/958: Bernardus de Loen cler. Monast. in art. bac. et in med. lic. (in curia presens) de lic. faciendi in med. doctoratum in curia statutis Colon. n. o. 1 aug. 25 S 189 90r, 20 aug. 1425 S 193 49v."@la .

:Messfeier a owl:Class ;
    rdfs:label "Messfeier"@de ;
    :stringInRGX "missa"@la,
        "missam ante diem"@la ;
    rdfs:subClassOf :Gottesdienst ;
    skos:definition "Achtung: Nicht verwechseln mit missa i.S.v. mittere (schicken)."@la ;
    skos:example "RG VII 00372: […] lic. celebrandi missam ante diem […]"@la .

:Mindestalter_Mangel a owl:Class ;
    rdfs:label "Mindestalter Mangel"@de,
        "defectus etatis"@la ;
    :stringInRG "def. et."@la ;
    rdfs:subClassOf :Mangel ;
    skos:definition "Eine Person möchte eine Weihe vor dem Erreichen des Mindestalters empfangen. Aus Gnadengesuchen mit dieser Thematik lassen sich Rückschlüsse auf das Alter des Petenten ziehen."@de ;
    skos:example "RG IV 00025: […] de disp. sup. def. et. […]"@la .

:Miscellanea_I a owl:Class ;
    rdfs:label "Miscellanea (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string,
        "RG VIII"^^xsd:string ;
    :stringInRG "A XII 121 A"^^xsd:string,
        "Misc. Arm."^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Arch. Vat. Mise. Arm. XII to 121A."^^xsd:string,
        "Archivio segreto Vaticano, Miscellanea"^^xsd:string ;
    skos:definition """Miscellanea bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Serie enthält unter anderen Zeugnisse der Visitationes liminum (Besuchsberichte/Inspektionen) aus den Jahren 1462 bis 1464. (RG VIII S. XLIII)"""@de ;
    skos:editorialNote """A XII 121 A (RG III);
Misc. Arm. (RG VIII)"""^^xsd:string .

:Mitgift a owl:Class ;
    rdfs:label "Mitgift"@de ;
    :stringInRGX "dotis"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Mitgift bezeichnet Vermögenswerte oder Geld, die bei einer Eheschließung von der Familie der Braut an den Bräutigam oder den gemeinsamen Haushalt eingebracht werden."@de ;
    skos:example "RG II 00024: Bertoldus d. Zorn domic. et Clara quond. Henrici Gurteler nata mul. Argent. m. exig. tertiam partem dotis ( disp. sunt sup. matrim. ) 12 iun. 1389 DC 1 96."@la .

:Moench a owl:Class ;
    rdfs:label "Mönch"@de ;
    :stringInRG "mon."@la,
        "monach."@la ;
    :stringInRGX "monachus"@la ;
    rdfs:subClassOf :Klosteramt_Amt ;
    skos:definition "Ein Mönch ist ein Mann, der in einem Orden die Profess abgelegt hat und in einer klösterlichen Gemeinschaft nach einer Ordensregel lebt. Vgl. Biedermann/de Vogüé, „Mönch, Mönchtum“, in: LexMA 6, Sp. 733–746."@de ;
    skos:editorialNote "Die Abkürzung mon. steht im RG selten für Mönch, meist jedoch für Kloster."@de ;
    skos:example "RG V 00124: Albertus de Hyndersteyn ex utr. de mil. gen., monach. prof. mon. s. Laurentii extra et prope muros Traiect. o. s. Ben. in suis fruct. adeo diminuti, quod monach. decenter sustentari n. possunt de disp. quod suffragio parentum benef. assequi vel partem bonorum hereditariorum suorum retin. val. ( conc. de uno benef. curato) 31. aug. 1443 S 392 212r, L 400 79v."@la .

:Ms_1223_1_Series_vol_4_I a owl:Class ;
    rdfs:label "Ms. 1223 1 (Series) vol. 4 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string ;
    :stringInRG "Dublin Trin. Coll. Ms. 1223 1 (Series) vol. 4"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Dublin ;
    skos:altLabel "Dublin, Trinity College Library, Ms. 1223 1 (Series) vol. 4"^^xsd:string ;
    skos:definition """Ms. 1223 1 (Series) vol. 4 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band gehört zu den Lateranregistern und wird heute in Dublin aufbewahrt. (Hermann Diener 1971 S. 338)"""@de .

:Ms_1223_Series_I_vol_2_und_3_I a owl:Class ;
    rdfs:label "Ms. 1223, Series I vol. 2 und 3 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG V"^^xsd:string ;
    :stringInRG "Dublin, TCD Ms 1223,2"^^xsd:string,
        "Dublin, TCD Ms 1223,3"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Dublin ;
    skos:altLabel "Dublin, Trinity College Library, Ms. 1223, Series I vol. 2 und 3"^^xsd:string ;
    skos:definition """Ms. 1223, Series I vol. 2 und 3 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Sie umfasst zwei Bände der Lateranregister in Halbledereinbänden mit Vorsatzblättern. Diese Bände werden heute in Dublin aufbewahrt. (Hermann Diener 1971 S. 338)"""@de .

:Nachsaenger a owl:Class ;
    rdfs:label "Nachsänger"@de,
        "subcantor"@la ;
    :stringInRG "succentor."@la ;
    :stringInRGX "succentor"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Nachsänger ist ein untergeordneter oder stellvertretender Cantor, der als succentor beziehungsweise subcantor dem führenden Cantor gegenübersteht und liturgische Gesangsaufgaben ausübt. Vgl. J. F. Angerer/D. v. Huebner, „Cantor“, in: LexMA 2, Sp. 1464–1465."@de ;
    skos:example "RG IV 01714: Conradus Croen presb. Paderburn. de conf. alt. X mil. mart. et succentor. Paderburn. vac. p. res. Tilmanni vel Gerardi Scuddecromen 5 dec. 1417 S 109 262v."@la .

:Neue_Provision a owl:Class ;
    rdfs:label "Neue Provision"@de ;
    :stringInRGX "nova prov."@la,
        "nova provisio"@la ;
    rdfs:subClassOf :Pfruendenvergabe ;
    skos:definition "Eine neue Provision ist eine erneute päpstliche Provision mit einer Pfründe, die der Supplikant bereits früher erworben hat und deren Rechtsgrundlage durch eine päpstliche Urkunde abgesichert werden soll. Sie wird meistens bei drohendem Rechtsstreit erbeten. Vgl. Bearbeitungshinweise, S. 46f."@de ;
    skos:example "RG V 00038: Adrianus Beys cler. Leod. dioc. de nova prov. de alt. s. Petri in colleg. eccl. b. Marie de Breda d. dioc. (3 m. arg. ) vac. p.o. Johannis Velkener 24. ian. 1434 S 292 184rs."@la .

:Nonne a owl:Class ;
    rdfs:label "Nonne"@de ;
    :stringInRG "monial."@la ;
    :stringInRGX "monialis"@la ;
    rdfs:subClassOf :Klosteramt_Amt ;
    skos:definition "Eine Nonne ist eine Frau, die in einem Orden die Profess abgelegt hat und in einer klösterlichen Gemeinschaft nach einer Ordensregel lebt. Vgl. Biedermann/de Vogüé, „Mönch, Mönchtum“, in: LexMA 6, Sp. 733–746."@de ;
    skos:example "RG V 00221: Anastasia filia com. Johannis de Nellenburg monial. professa mon. ss. Felicis et Regule abbat. Thuricen. o. s. Ben. Constant. dioc., prius in o. fr. herem. s. Aug. constit. de lic. assec. qualescumque dign. 22. sept. 1431 S 271 37r."@la .

:Notar_des_Kammertribunals a owl:Class ;
    rdfs:label "Notar des Kammertribunals"@de,
        "notarius auditoris camere"@la ;
    :stringInRGX "notarius in curia auditoris camere"@la ;
    rdfs:subClassOf :Kuriennotar ;
    skos:definition "Ein Notar des Kammerauditors ist ein an der Kurie des päpstlichen Kammerauditors tätiger Notar (notarius auditoris camerae), der die beim Kammertribunal anhängigen Verfahren protokollierte und beurkundete. Vgl. Thomas Frenz, „Notarius“, in: LexMA 6, Sp. 1275–1276."@de ;
    skos:example "RG 1/3459: Theodericus Crakenberch (Crakenbergh) de Davantria cler. Traiect. dioc. fit notarius in curia auditoris camere 3 ian. 1394 V 308 44 v."@la .

:Notariatsinstrument a owl:Class ;
    rdfs:label "Notariatsinstrument"@de ;
    :stringInRG "instr."@la,
        "instrum."@la ;
    :stringInRGX "instrumentum"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Urkunde eines Notars; im RG: instrumentum"@de .

:Numerischer_Wert a owl:Class ;
    rdfs:label "Numerischer Wert"@de ;
    skos:definition "Ein numerischer Wert ist eine Zahl, die eindeutig kodiert werden kann."@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E60_Number> .

:Obligationes_communes_I a owl:Class ;
    rdfs:label "Obligationes communes (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string ;
    :stringInRG "OC"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Camera Apostolica, Obligationes pro Communibus Servitiis"^^xsd:string,
        "Archivio Segreto Vaticano, Obligationes communes"@la ;
    skos:definition """Obligationes communes bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

"Die Bände dieser Serie enthalten in der Kammer geschriebene Protokolle über die eidliche Verpflichtung, welche die in Konsistorialverhandlungen auf Bistümer und Abteien Providierten wegen Entrichtung der Annaten und Servitien ablegten." (RG VII S. XXIV)"""@de .

:Obligationes_particulares_I a owl:Class ;
    rdfs:label "Obligationes particulares (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "OP"@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Obligationes particulares"@la ;
    skos:definition """Obligationes particulares bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

"Es sind in der Kammer geschriebene Protokolle über
Verhandlungen mit verschiedenen mercatores curiam sequentes: Diese übernahmen bestimmte von Auswärtigen impetrierte Bullen in einem vom Kämmerer bzw. Vizekämme-
rer sowie vom Thesaurar oder Vizethesaurar versiegelten Paket und verpflichteten sich, binnen einer Frist von meistens sechs Monaten entweder die vom Petenten geschuldeten
Annaten und Servitien der Kammer einzuliefern oder aber das Paket mit unverletzten Siegeln zurückzugeben." (RG VII S. XXIV)"""@de .

:Oeffentlicher_Notar a owl:Class ;
    rdfs:label "Öffentlicher Notar"@de,
        "notarius publicus"@la ;
    :stringInRGX "notarius publicus"@la ;
    rdfs:subClassOf :Rechts-_und_Beurkundungsaemter ;
    skos:definition "Ein öffentlicher Notar (notarius publicus) ist in diesem Kontext eine durch kaiserliche Autorisation bestellte Person, die befugt ist, unter Einhaltung festgelegter Beurkundungsformen öffentliche Urkunden mit voller Beweiskraft (fides publica) auszustellen und diese eigenhändig mit einem unveränderlichen Notarszeichen zu unterzeichnen. Vgl. Schuler, „Notar, Notariat, A. Deutsches Reich, II. Öffentliches Notariat“, in: LexMA 6, Sp. 1272–1273."@de ;
    skos:editorialNote "Päpstlich autorisierte Notare sind begrifflich verwandt, gehören aber im RG-Modellierungskontext nicht zu den weltlichen Ämtern."@de ;
    skos:example "RG 1/3696: Wenceslaus dictus Passer altarista in eccl. Prag., qui de publicatione litterarum et processuum pape instrumenta ut notarius publicus sub periculo corporis confecit de can. sub expect. preb. eccl. s. Petri Wissegraden. prope Pragam S 55 65 v."@la .

:Offizial a owl:Class ;
    rdfs:label "Offizial"@de ;
    :stringInRG "offic."@la,
        "official."@la ;
    :stringInRGX "officialis"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Offizial ist der Stellvertreter des Bischofs in der Gerichtsbarkeit und steht als gelehrter, abberufbarer bischöflicher Beamter an der Spitze des Offizialats. Das Amt entwickelte sich um das 13. Jahrhundert regional und zeitlich unterschiedlich. Als Einzel-Berufsrichter übte der Offizial die umfassende geistliche Gerichtsbarkeit in der Diözese aus, die vom Bischof als oberstem geistlichen Gerichtsherrn abgeleitet war. Vgl. H. Zapp, „Offizial“, in: LexMA 6, Sp. 1370–1371."@de ;
    skos:editorialNote "Die Abkürzung offic. ist kontextabhängig zu prüfen, da sie häufig für officium und nicht für den Offizial steht."@de ;
    skos:example "RG II 00217: Stanislaus Prus can. et offic. Poznan. succollect. in civ. et dioc. Poznan. a Dobrogostio collect. deput. 85 C 320."@la .

:Oratorium a owl:Class ;
    rdfs:label "Oratorium"@de ;
    :stringInRGX "oratorium"@la ;
    rdfs:subClassOf :Kirchliche_Institution ;
    skos:definition "Ein Oratorium ist ein Sakral- bzw. Gebetsraum, der für Gottesdienst, Gebet oder Andacht bestimmt ist. Im RG kommt der Begriff selten vor und erscheint häufig als Synonym oder nähere Entsprechung zu capella, etwa in der Formulierung capella sive oratorium."@de ;
    skos:example "RG IX 04540: […] de erig. oratorium sive domum c. eccl. pro fratribus o. pred. sub regulari observ. […]"@la,
        "RG VII 02817: […] de lic. destruendi capel. b. Marie virg. in Swanga prope Dachou d. dioc. sub limitibus par. eccl. in Mitterndorf d. dioc. sitam et construendi novum oratorium in loco decenti et uniendi d. capel. […]"@la,
        "RG VIII 00523: […] nullus infra paroch. d. op. sine consensu ipsarum capel. sive oratorium construere presumat 12. mai. 1460 S 530 124r-125v."@la .

:Ordenswechsel a owl:Class ;
    rdfs:label "Ordenswechsel"@de ;
    :stringInRGX "ad d. mon. et ord. transivit"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Übertritt von einem religiösen Orden in einen anderen; vgl. Klosterübertritt."@la ;
    skos:example "RG I 00020: […] lic. transeundi ad o. s. Aug. […]"@la,
        "RG V 00649: fr. Bartholomeus Lombardi (Bombardi) (de Sicilia, de Regno) monach. mon. s. Galli de Mezio (Magio, Mozio, Mugra) o. s. Ben. Aquileg. dioc. de benef. Concordien. dioc. 1. apr. 41 S 372 222vs, de ref. c. express. quod prius fr. o. pred. fuit et de auct. ap. ad d. mon. et ord. transivit 7. iun. 1441 S 374 61r, L 384 310vss."@la .

:Ostiarier a :Niedere_Weihegrade,
        owl:NamedIndividual ;
    rdfs:label "Ostiarier"@de ;
    skos:definition "Ein Ostiarier ist ein Kleriker mit Ostiariat, einer niederen Weihe, die den Dienst des Türhüters bezeichnet. Vgl. Sander, „Ostiarier“, in: LThK 7, Sp. 1202f."@de .

:Paepstliche_Kanzlei a owl:Class ;
    rdfs:label "Päpstliche Kanzlei"@de ;
    :stringInRG "canc."@la,
        "canc. ap."@la ;
    :stringInRGX "cancelleria"@la,
        "officium cancellarie"@la ;
    rdfs:subClassOf :Kuriale_Institution ;
    skos:definition "Die päpstliche Kanzlei ist eine kuriale Institution, die für die Ausfertigung, Registrierung und formale Beglaubigung päpstlicher Urkunden zuständig war."@de ;
    skos:example """RG II 09402: 
Roterus de Balhorn mag. not. et officium cancellarie regens litt. passus 8 oct. 1409 V 337 127."""@la,
        "RG V 00563: […] canc. ap. regenti assistens, fam. pape, a R. cur. pro suis negotiis ad nonnullas partes Alamannie recessurus salvus conductus c. comitiva 6 personarum 20. iul. 1432 V 372 39v."@la,
        "RG VI 03019: Johannes Heydecker (Haidecker) rect. par. eccl. in Amlungstat Bamberg. dioc. secr. Antonii ep. Bamberg. in cancelleria supplic. d. ep. de disp. n. prom. […]"@la .

:Paepstlicher_Akolyth a owl:Class ;
    rdfs:label "Päpstlicher Akolyth"@de ;
    :stringInRG "acol. pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein päpstlicher Akolyth ist ein kuriales Amt, das ursprünglich bestimmte liturgische Hilfsdienste umfasste, etwa das Überbringen von Hostien aus der Papstmesse in die Titelkirchen oder die Hilfe bei der Brotbrechung. Vgl. Bearbeitungshinweise, S. 66."@de ;
    skos:example "RG IV 00537: Antonius Andree can. Aquileg. fit acol. pape et iuravit 11 mai. 18 LO 1 14v, 21 mai. 1418 LO 2 15v."@la .

:Paepstlicher_Barbier a owl:Class ;
    rdfs:label "Päpstlicher Barbier"@de ;
    :stringInRGX "barbitonsor pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein päpstlicher Barbier ist ein dem Papst beziehungsweise der päpstlichen Hofhaltung zugeordneter Barbier, der als nicht universitär ausgebildeter medizinischer Praktiker am päpstlichen Hof tätig sein konnte und dort persönliche Dienste, heilkundliche Aufgaben sowie gelegentlich besondere Aufträge im Umfeld des Papstes übernahm. Vgl. Claire Clément, „Barbier du pape, chirurgien dans la cité. Questionner le statut et l’activité médicale d’un obligé du pontife, Robin de Singallo (†1381)“, in: Médiévales 88, 2025, S. 163–182; vgl. „Barbier“, in: LexMA 1, Sp. 1444."@de ;
    skos:example "RG V 00185: Alexander (filius Angelini) Goensch (Goench, Goentsch, Gonchs) cler. Romanus, fam. pape cui s.d. 4. nov. 39 can. et preb. eccl. s. Johannis Constant. (6 m. arg. ) vac. p.o. Gregorii Sydaneger coll. sunt: o.s.a. p. Johannem Goensch patrem suum barbitonsorem pape 27. nov. 1439 A 8 99v."@la .

:Paepstlicher_Bote a owl:Class ;
    rdfs:label "Päpstlicher Bote"@de ;
    :stringInRGX "nuntius ap."@la,
        "nuntius ap. sed."@la,
        "nuntius pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein päpstlicher Bote ist ein rangniedriger päpstlicher Gesandter, der in den Quellen meist als nuntius und seltener als legatus missus bezeichnet wird. Er ist von den eigentlichen legati a latere, den „von der Seite“ des Papstes entsandten Legaten, zu unterscheiden. Vgl. D. Girgensohn, „Legat, päpstlicher“, in: LexMA 5, Sp. 1795–1796."@de ;
    skos:example "RG III 00102: Ludouicus de Baro tit. XII. apl. presb. card. fit nuntius ap. cum pot. legati a latere ad partes Francie in Remen. Senon. Rothomag. Turon. Trever. provin., Lingon. et Leod. dioc., Lugdun, et Colon. provin. 11 iul. 1409 Ind. 323 145."@la .

:Paepstlicher_Kamerar a owl:Class ;
    rdfs:label "Päpstlicher Kamerar"@de ;
    :stringInRGX "camerarius pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Der päpstliche Kamerar ist der Vorsteher der Apostolischen Kammer und damit ein leitender kurialer Amtsträger im Bereich der päpstlichen Finanz- und Kammerverwaltung; er konnte durch den Vizekamerar vertreten werden."@de ;
    skos:editorialNote "Die Bezeichnung camerarius ist kontextabhängig zu prüfen, da sie unterschiedliche Kämmererämter bezeichnen kann, insbesondere den päpstlichen Kamerar, den weltlichen Kämmerer oder den Kämmerer im Stift."@de ;
    skos:example "RG V 00353: Andreas filius magnifici mil. dom. Czeschkovis de Iambiniza (Dambnizc) nob. vir, cler. Gneznen. dioc., fam. Francisci [Condulmari] card. et camerarii pape salvus conductus c. 3 fam. 5. iul. 1435 DC 19 105v."@la .

:Paepstlicher_Kaplan a owl:Class ;
    rdfs:label "Päpstlicher Kaplan"@de ;
    :stringInRG "ap. sedis capellan."@la,
        "capellan. pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein päpstlicher Kaplan ist ein Kaplan des Papstes, der an der päpstlichen Kurie tätig war und dem liturgischen beziehungsweise persönlichen Dienst im Umfeld des Papstes zugeordnet ist."@de ;
    skos:example "RG I 00046: Albertus Haegge monach. mon. omn. SS. in Schafusa o. s. Ben. Constant. dioc. fit capellan. pape 15 nov. 1380 A 225 473 V 293 18v."@la,
        "RG I 00049: Albertus Haubt can. Bamberg. de can. et preb., quos Ernestus de Sebeck ap. sedis. capellan. in eccl. Herbip. obtinebat S 62 70."@la .

:Paepstlicher_Legat a owl:Class ;
    rdfs:label "Päpstlicher Legat"@de ;
    :stringInRGX "legatus Romanus"@la,
        "legatus ap."@la,
        "legatus pape"@la,
        "sed. ap. legatus"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein päpstlicher Legat ist ein vom Papst beauftragter Gesandter, der außerhalb Roms päpstliche Interessen wahrnimmt und als Stellvertreter des Papstes mit besonderen kirchlichen Vollmachten handeln kann. Seit der Mitte des 11. Jahrhunderts wurden Legaten insbesondere in entferntere Gebiete der abendländischen Christenheit entsandt; sie konnten dem lokalen Episkopat übergeordnet sein, Partikularsynoden leiten, über Bischöfe richten, Visitationen durchführen und kirchliche Reformen fördern. Zu unterscheiden sind besonders die meist kardinalizischen legati a latere, die unmittelbar „von der Seite“ des Papstes entsandt wurden, die rangniedrigeren legati missi beziehungsweise nuntii und die legati nati, also Prälaten mit dauerhaftem Stellvertretungsrecht für ein bestimmtes Gebiet. Vgl. D. Girgensohn, „Legat, päpstlicher“, in: LexMA 5, Sp. 1795–1796."@de ;
    skos:editorialNote "Bei der Bezeichnung legatus kann im RG auch ein Papstname stehen, etwa legatus Martini V."@de ;
    skos:example "RG V 00672: Basilea ( 1 )  concil. ecomenicum in civit. B.: congregatum, quo primum Julianus [de Cesarinis] s. Angeli diac. card. legatus Martini V. […]"@la,
        "RG VIII 00513: Bessarion (Bis(s)arion) ep. Tusculan. card. Nicenus nunc. , sed. ap. legatus de latere ad Germanie sive Alamanie partes facult. consecr. eccl. ac mon. 1460 sine die V 475 58v."@la .

:Paepstlicher_Lektor a owl:Class ;
    rdfs:label "Päpstlicher Lektor"@de ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein päpstlicher Lektor ist ein kurialer Bediensteter, der päpstliche Urkunden im Rahmen sogenannter Lektionen nochmals verlas. Seine genaue Tätigkeit und der Zweck dieser erneuten Verlesung sind für das RG nicht näher bestimmbar; belegt sind regelmäßige Lektionen, deren Abrechnung lektionenweise erfolgte und bei denen die Urkunden wohl auch lektionenweise zum Register eingeliefert wurden. Vgl. RG 3, S. 22*."@de ;
    skos:example "RG VII 00385: Conradus Ingenwin(c)kel de Capella cler. Colon. ( dioc. ) fam. ap. surrog. Johanni de Macaronibus cler. Penestrin. ad off. lectorie litt. ap. in bullaria ap. vac. p. o. Johannis Barne 3 mai. 1457 V 465 306rss."@la .

:Paepstlicher_Stallmeister a owl:Class ;
    rdfs:label "Päpstlicher Stallmeister"@de ;
    :stringInRGX "magister stabuli pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein päpstlicher Stallmeister (magister stabuli pape) ist ein Amtsträger der päpstlichen Hofhaltung, der dem päpstlichen Stall zugeordnet war. Seine genaue Zuständigkeit ist gesondert zu prüfen."@de ;
    skos:example "RG V 01031: Conradus (de Almania) (II) fam. [Johannis de Mileto] soldani pape magister stabuli pape: solv. 54 fl. pro venditione 7 equorum 31. decb. 1439 IE 404 48r, IE 405 48r."@la .

:Paepstlicher_Thesaurar a owl:Class ;
    rdfs:label "Päpstlicher Thesaurar"@de ;
    :stringInRG "thesaur. pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein päpstlicher Thesaurar ist ein hoher Bediensteter der Apostolischen Kammer, dem die Kassenverwaltung, insbesondere die Führung des Hauptbuches der Introitus et Exitus, sowie die Verfolgung der Beitreibung der Kammereinnahmen oblag. Vgl. RG 3, S. 28*."@de ;
    skos:editorialNote "Der päpstliche Thesaurar ist vom Thesaurar als Stiftsamt zu unterscheiden."@de ;
    skos:example "RG III 01561: Luphardus Tepoldi (Polt; Depolt) de Benrade cler. Colon. dioc. scribens in thesaur.: recipit a thesaur. pape 2 fl. pro multis scripturis factis pro cam. ap. ac pro eundo Ostiam in negotiis cam. 5 mai. 1413 IE II 128;."@la .

:Papst a owl:Class ;
    rdfs:label "Papst"@de ;
    :stringInRG "ap."@la,
        "ap. sed."@la ;
    :stringInRGX "papa"@la,
        "pontifex"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Der Papst ist das Oberhaupt der katholischen Kirche. Vgl. G. Schwaiger (?), „Papst, Papsttum“, in: LexMA 6, Sp. 1667."@de ;
    skos:editorialNote "In Patrozinien wie St. Nikolaus oder St. Emmeram ist pontifex als heiliger Bischof zu verstehen; eine Verwechslungsgefahr mit amtierenden Bischöfen besteht im RG-Kontext kaum, da zeitgenössische Bischöfe nicht mit pontifex bezeichnet werden."@de ;
    skos:example "RG V 00075: Alamania seniores magistri nunc. et universe persone ministerii sutorum de A. R. cur. sequentes: de lic. celebrandi div. off. p. proprium presb. in aliqua eccl. vel loco ubi papa c. R. cur. residerit 22. sept. 1439 S 363 148vs."@la .

:Papstfamiliar a owl:Class ;
    rdfs:label "Papstfamiliar"@de ;
    :stringInRG "fam. pape"@la ;
    rdfs:subClassOf :Familiar ;
    skos:definition "Ein Papstfamiliar ist eine Person, die zum engeren persönlichen Hof- oder Verwaltungsumfeld des Papstes gehört."@de ;
    skos:example "RG III 00257: Andreas Susenhaimmer mil. Aquileg. dioc. et Elisabeth eius uxor fit fam. pape 23 dec. 1414 L 175 88."@la .

:Parament a owl:Class ;
    rdfs:label "Parament"@de ;
    :stringInRGX "paramenta"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Textilien, die im Kirchenraum und in der Liturgie Verwendung finden."@de ;
    skos:example "RG II 00424: Altach inferior (int. Althe) abb. etc. mon. o. s. Ben. Patav. dioc. lic. consecr. paramenta 8 ian. 1404 L 115 99."@la .

:Paris_L_25_A_I a owl:Class ;
    rdfs:label "Paris L 25 A (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG X"^^xsd:string ;
    :stringInRG "Paris L 25 A 8"^^xsd:string,
        "Paris L 25 A 9"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Paris ;
    skos:altLabel "Paris L 25 A 8 = Paris, Archives Nationales"^^xsd:string ;
    skos:definition """Paris L 25 A bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Es handelt sich um Registerbände, in denen sich Kleriker zur Zahlung von Annaten für ihre erhaltenen Pfründen verpflichteten. Diese Bände befinden sich heute in den französischen Nationalarchiven in Paris. (RG X S. LIX)"""@de .

:Paris_L_26_A_I a owl:Class ;
    rdfs:label "Paris L 26 A (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG X"^^xsd:string ;
    :stringInRG "Paris L 26 A"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Paris ;
    skos:altLabel "Paris L 26 A 10"^^xsd:string,
        "Paris L 26 A 31"^^xsd:string,
        "Paris L 26 A 32"^^xsd:string ;
    skos:definition """Paris L 26 A bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Bände gehören zu den Annatenregistern und umfassen den Zeitraum von ca. 1482 bis 1484. Sie werden gegenwärtig in den französischen Nationalarchiven in Paris aufbewahrt. (RG X S. LIX)"""@de .

:Paris_L_52_D_5_I a owl:Class ;
    rdfs:label "Paris L 52 D 5 (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG X"^^xsd:string ;
    :stringInRG "Paris L 52 D 5"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Paris ;
    skos:definition """Paris L 52 D 5 bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Bei dem Band handelt es sich um ein Quittungsbuch, das dem Bestand des Fondo Camerale Primo zuzurechnen ist. Er befindet sich heute in den französischen Nationalarchiven in Paris. (RG S. XLVI)"""@de .

:Patriarch a owl:Class ;
    rdfs:label "Patriarch"@de ;
    :stringInRG "patr."@la ;
    :stringInRGX "patriarcha"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Patriarch ist ein hoher kirchlicher Würdenträger, der in einem Patriarchat über den zugehörigen Metropolien und Bistümern eine übergeordnete Amts- und Jurisdiktionsgewalt ausübt und in der Regel an der Weihe oder Bestätigung von Metropoliten und Bischöfen beteiligt ist. Im Mittelalter bezeichnet der Begriff besonders die Vorsteher bedeutender Patriarchate wie Konstantinopel, Alexandria, Antiochia und Jerusalem; Rom hatte eine Sonderstellung, sein Oberhaupt wurde meist als Papst bezeichnet. Vgl. G. Prinzing/K.-P. Todt, „Patriarchat“, in: LexMA 6, Sp. 1785–1786."@de ;
    skos:editorialNote "Die Abkürzung patr. ist kontextabhängig zu prüfen, da sie nicht nur für Patriarch, sondern auch für Patron beziehungsweise Patronat stehen kann."@de .

:Patron a owl:Class ;
    rdfs:label "Patron"@de ;
    :stringInRG "patr."@la,
        "patron."@la ;
    :stringInRGX "patronus"@la ;
    rdfs:subClassOf :Funktion ;
    skos:definition "Ein Patron ist eine Person, Laie oder Kleriker, oder eine Institution, die ein kirchliches Stift gestiftet oder mit Rechten ausgestattet hat und dadurch bestimmte Schutz-, Einfluss- oder Mitbestimmungsrechte gegenüber dem Stift besitzt, vgl. Patronatsrecht."@de ;
    skos:example "RG V 08288: Sigismundus R.I. Sigismundus Romanorum, Ungarie et Boemie Rex eius curiales et curiam sequentes rex Ungarie et patronus eccl. b. Marie Alberegalis Vesprimien. dioc. […]"@la .

:Patronatsrecht a owl:Class ;
    rdfs:label "Patronatsrecht"@de ;
    :stringInRG "iur. patron."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"Das P.srecht wird (in kirchl. Hinsicht) als die Summe von Rechten und Pflichten definiert, die dem Stifter (→Stiftung) einer Kirche, Kapelle oder eines →Benefiziums und deren Rechtsnachfolgern zukommen. […] P.srechte sind häufig durch Erbauung oder Ausstattung einer Kirche, Zurverfügungstellung des Grundes (dos, aedificatio und fundus) oder auf hoheitl. Weise und durch Vertrag (→Konkordat) begründet worden. […] Der Patron hat das Recht auf Unterhalt im Notfall, aber auch Ehrenrechte (Anbringung des Familienwappens in der Pfarrkirche, Ehrenplatz, Vorrang bei Prozessionen), das Recht auf Einsichtnahme in die Verwaltung des Kirchenvermögens und das Zustimmungsrecht bei Veränderungen des Benefiziums oder der Pfarrei (z. B. Zusammenlegungen). Zur Hauptpflicht des Patrons gehört die Baulast, die ihre Wurzel in der Eigenkirche hat. […]\" (R. Puza, \"Patronat, -srecht, II. Westen\", in: LexMA 6, Sp. 1809-1810)"@de ;
    skos:example "RG IV 00955: […] de reserv. iuris patron. […]"@la,
        "RG V 01454: […] de transl. iur. patron. […]"@la,
        "RG VIII 02896: […] c. derog. iur. patron. […]"@la .

:Pauliner a owl:Class ;
    rdfs:label "Pauliner"@de ;
    :stringInRG "fr. s. Pauli herem. o. s. Aug."@la,
        "o. s. Pauli primi herem."@la,
        "s. Pauli primi heremite"@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Pauliner sind ein religiöser Orden. \"Der Orden der Pauliner ging aus mehreren Eremitengemeinschaften hervor. Auf eine der wichtigsten dieser Gemeinschaften hatte Eusebius, Kanoniker von Esztergom († 1270), einen prägenden Einfluss. 1308 wurden die Eremitengemeinschaften auf Veranlassung Papst Clemens V. zu den Pauliner-Eremiten zusammengeschlossen, die die Augustinusregel annahmen und als selbständiger Orden anerkannt wurden. Der noch lange Zeit eremitisch-monastisch geprägte Orden verbreitete sich schnell in Ungarn, Österreich, Deutschland und Polen. 1786 hob Kaiser Joseph II. den Orden auf, nur Niederlassungen in Krakau und Tschenstochau blieben erhalten. Im 20. Jahrhundert kam es zu einer Erneuerung des Ordens.\" (https://database.factgrid.de/wiki/Item:Q640768)"@de .

:Petentenvita a owl:Class ;
    rdfs:label "Petentenvita"@de ;
    rdfs:subClassOf :RG-Strukturelement ;
    skos:definition "Eine Petentenvita ist eine Sammlung von Regesten für je einen Bittsteller/Gruppe von Bittstellern. Sie besteht - bis auf Ausnahmen im RG 1 - aus einem Kopf und mindestens einem Regest."@de .

:Pfalzgraf a owl:Class ;
    rdfs:label "Pfalzgraf"@de ;
    :stringInRGX "comes palatinus"@la,
        "palatinus"@la ;
    rdfs:subClassOf :Graf ;
    skos:definition "Ein Pfalzgraf war im Mittelalter ein hoher königlicher Amtsträger mit besonderen, königsnahen Aufgaben. Der Titel stammt vom lateinischen comes palatinus, also „Graf des Palastes“ oder „Pfalzgraf“. Ursprünglich war ein Pfalzgraf für eine Königspfalz zuständig. Eine Königspfalz war ein Aufenthalts- und Verwaltungsort des Königs, da mittelalterliche Herrscher meist keine feste Hauptstadt hatten, sondern durch ihr Reich reisten. Der Pfalzgraf verwaltete dort königliche Güter, sprach im Namen des Königs Recht und übernahm Verwaltungsaufgaben. Im Laufe des Mittelalters wurde aus diesem Amt vielerorts ein erblicher Adelstitel. Der Pfalzgraf war dann nicht mehr nur ein königlicher Beamter, sondern ein mächtiger Fürst mit eigenen Herrschaftsrechten. Besonders bedeutend war der Pfalzgraf bei Rhein. Aus diesem Amt entwickelte sich später die Kurpfalz; der Pfalzgraf bei Rhein gehörte zu den Kurfürsten, also zu den Fürsten, die den römisch-deutschen König wählen durften."@de ;
    skos:example "RG IV 08916: Johannes com. palat. Reni et Bavarie ac Hollandie dux comesque Hannonie comes palatinus etc. et Elizabeth uxor: interd. 20 febr. 1423 L 237 64v."@la,
        "RG VI 01864: Henricus com. Goricie Aquileg. dioc. palatinus Karinthie: de disp. sup. esu carnium 28. mai. 1450 S 444 201r."@la .

:Pfarrer a owl:Class ;
    rdfs:label "Pfarrer"@de,
        "presbiter parochialis ecclesie"@la ;
    :stringInRG "presb. par. eccl."@la ;
    rdfs:subClassOf :Pfarrkirchenamt ;
    skos:definition "Ein Pfarrer ist ein Priester, dem die Leitung einer Pfarrei und die seelsorgliche Verantwortung für die zugehörige Pfarrgemeinde und Pfarrkirche übertragen ist."@de ;
    skos:example "RG V 03808:  Jodocus Kaseler cler. Wratislav. dioc. de commiss. priv. Johannis Koningesselder presb. par. eccl. in Kulbach Bamberg. dioc. (6 m. arg. ) propter contemptum clavium et de prov. ipsi J. de ea 17. iun. 1436 S 324 26rs."@la .

:Pfarrkirche a owl:Class ;
    rdfs:label "Pfarrkirche"@de ;
    :stringInRG "par. eccl."@la ;
    :stringInRGX "par. ecclesia"@la,
        "parochialis ecclesia"@la ;
    rdfs:subClassOf :Kirche ;
    skos:definition "Eine Pfarrkirche ist die Hauptkirche einer Pfarrei, in der ein Pfarrer tätig ist und regelmäßig Gottesdienste, Sakramente und seelsorgliche Aufgaben erfüllt."@de .

:Pfarrrektor a owl:Class ;
    rdfs:label "Pfarrrektor"@de,
        "rector (parochialis ecclesie)"@la ;
    :stringInRG "rect."@la,
        "rect. eccl."@la,
        "rect. par. eccl."@la ;
    rdfs:subClassOf :Pfarrkirchenamt ;
    skos:definition "Ein Rektor einer Pfarrkirche ist der Leiter einer Pfarrkirche. Vgl. H. Heinemann, „Rektor“, in: LexMA 7, Sp. 531–532."@de ;
    skos:example "RG II 00068: Gobelinus Person rect. par. eccl. s. Pancratii Paderburn. succollect. in civ. et dioc. Paderburn. a Colino collect. deputatus 86 C 323."@la .

:Pfarrsprengel a owl:Class ;
    rdfs:label "Pfarrsprengel"@de ;
    :stringInRGX "parochia"@la ;
    rdfs:subClassOf :Kirchliche_Institution ;
    skos:definition "Ein Pfarrsprengel ist der rechtlich abgegrenzte Zuständigkeitsbereich einer Pfarrei, dessen Gläubige der seelsorglichen Betreuung eines Pfarrers zugeordnet sind. Vgl. Peter Kramer, „Pfarrei“, in: LThK 8, 3. Aufl., Sp. 162."@de ;
    skos:example "RG VII 01831: Johannes Sluters cler. Leod. dioc. fam. ap. motu pr. de perp. vicar. s. Anthonii in Millis in parochia de Bakel d. dioc. (2 m. arg. ) vac. in cur. p. o. Gerardi Celen 30 oct. 1456 S 494 92rs."@la .

:Pfruende_behalten a owl:Class ;
    rdfs:label "Pfründe behalten"@de ;
    :stringInRGX "retinendi quodcunque benef."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Erteilung einer Erlaubnis zum Behalten einer Pfründe."@de ;
    skos:example "RG I 01290: […] lic. retinendi quodcunque benef. […]"@la .

:Pfruende_wird_besetzt_durch a owl:ObjectProperty ;
    rdfs:label "Pfründe wird besetzt durch"@de,
        "benefice is conferred by"@en ;
    rdfs:domain :Pfruende ;
    rdfs:range :Akteur ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einer Pfründe den Akteur zu, der sie in der Funktion als Kollator besetzt."@de ;
    skos:editorialNote "Bei mehr als einer Pfründe und mehr als einem Kollator (z.B. verbunden durch et oder necnon) bezieht sich die erste Kollaturangabe auf die erste Pfründe und die zweite Kollaturangabe auf die zweite Pfründe usw., vgl. \"prov. de 2 benef. ad coll. ep. etc. Ratisbon. necnon prep. etc. mon. s. Nicolai e. m. Patav. o. s. Aug.\"."@de .

:Pfruendenhaeufung a owl:Class ;
    rdfs:label "Pfründenhäufung"@de ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition """"Da jedoch das Übel [= Bekleidung mehrerer Kirchenämter] fortdauerte, verordnete die dritte Lateransynode 1179, daß in Zukunft niemand mehr mehrere Dignitäten oder Pfarrkirchen besitzen könne […]" (Sägmüller, Kirchenrecht I, S. 299).

"In den Zusammenhang mit Pfründenerwerb und - besitz gehören einige Dispensformulare, insbesondere die Bitte um Erwerb inkompatibler Benefizien. Die häufigere Form ist: Ein Supplikant nennt sich mit seiner Pfründe, die er schon besitzt und bittet um Ausnahmegenehmigung (Dispens), eine weitere Pfründe zu erwerben, die er nach kanonischem Recht eigentlich nicht gleichzeitig mit der erstgenannten besitzen darf, die also inkompatibel ist. Im Rep. Germ. wird dieser Fall so wiedergegeben:
Johannes P. rect. par. eccl. in O. M. dioc.: de disp. ut unac. d. par. eccl. (4 m. arg.) aliud incompat. benef. recip. valeat c. pot. perm. etsi 2 par. eccl. ad 5 an.
Bemerkungen:
Das sonst abgekürzte aliud = al. muss ausgeschrieben werden, um deutlich zu machen, dass nur um eine einzige inkompatible Pfründe gebeten wird. Gelegentlich kommen Bitten vor um: al. 2 incompat. benef.
Die Tauschberechtigung (c. pot. perm.) versteht sich von selbst, da der Supplikant auf dem Tauschwege wieder in den Besitz kompatibler Pfründen gelangen sollte, wird aber seit Bd. 7 (Calixt III.) regelmäßig angegeben und ist sinnvoll mit Blick auf die häufig folgende Einschränkung in Bezug auf die Pfarrkirchen.
Die Einschränkung, dass 2 Pfarrkirchen gleichzeitig nur für eine bestimmte Frist besessen werden dürfen, findet sich an verschiedener Stelle: gelegentlich schon im Text einer Supplik, häufiger im Genehmigungsvermerk oder/ und in den Klauseln. Kommt sie im Text vor, so hat sie die o. a. Gestalt: etsi 2 par. eccl. ad 5 an. - mit gewissen stilistischen Schwankungen - und wird so vorzugsweise im Rep. Germ. angegeben. Kommt sie nur in der Klausel vor, so erscheint sie - wie bei Klauseln im Rep. Germ. üblich - hinter dem Regest durch Komma getrennt mit dem charakteristischen Et.
Häufig fehlt die Angabe des Pfründwertes!
Daneben gibt es eine Form, in der der Supplikant sich nicht als Besitzer einer inkompatiblen Pfründe nennt. Hier entfällt das umständliche .... ut unac. ... recip. valeat ...., die Bitte lautet:
de disp. ad 2 incompat. benef.
Es folgen dann die entsprechenden Angaben: ggf. etsi 2 par. eccl. ad 3 an. ....
Für beide Formen gilt: Alle übrigen Angaben in den meist recht langen Suppliken etwa über die verschiedenen Arten der incompat. Pfründen, ob specialiter oder generaliter ad vitam etc. werden vom Rep. Germ. nicht berücksichtigt." (RG Bearbeitungshinweise, S. 51)"""@de ;
    skos:example "RG II 00681: […] disp. sup. incompat. […]"@la,
        "RG II 01982: […] ad aliud benef. incompat. […]"@la,
        "RG III 00058: […] cum disp. retin. decan. cum prepos. ad 4 an. […]"@la,
        "RG V 00004: […] de uberiori disp. sup. def. nat. […]"@la .

:Pfruendenresignation a owl:Class ;
    rdfs:label "Pfründenresignation"@de,
        "resignatio"@la ;
    :stringInRG "resign."@la ;
    :stringInRGX "resignare"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"Gelegentlich wird die generelle Erlaubnis erteilt, Pfründen zu resignieren oder zu tauschen. Diese Erlaubnis bezieht sich auch auf die künftig zu erwerbenden Benefizien, was im Regest nicht eigens zum Ausdruck gebracht wird.\" (Bearbeitungshinweise, S. 63f.)"@de ;
    skos:example "RG I 01101: […] lic. permutandi beneficia resignandique […]"@la,
        "RG IX 00602: Bruno Cluyt (Clayt) (de Werda) cler. Colon. dioc. Berardi tit. s. Sabine presb. card. fam. de disp. ut par. eccl. ut supra extra cur. resignare val. 28. nov. 1470 S 661 139vs."@la,
        "RG VIII 02421: Jodocus Nusser (Musser) presb. Herbip. dioc. de adm. resign. Conradi Lutz et prov. sibi de par. eccl. s. Kiliani et soc. eius in Marckerlbach (Marckterelbach) d. dioc. (9 m. arg. ) c. reserv. pens. ann. 30 fl. renen., n. o. perp. s. c. benef. ad alt. s. Nicolai in par. eccl. s. Kiliani op. Winsenhem (Windeszhem) <d. dioc.> (3 m. ) quod possidet 12. nov. 1463 S 569 22vs., L 594 135vss."@la .

:Pfruendenresignationsempfang a owl:Class ;
    rdfs:label "Pfründenresignationsempfang"@de ;
    :stringInRGX "recipiendi resignationem benef."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Pfründenresignationsempfang bezeichnet einen thematischen Bezugspunkt, auf den sich eine Lizenz oder ein anderer Gnadenerweis bezieht, wenn einer Person die Befugnis eingeräumt wird, die Resignation einer kirchlichen Pfründe entgegenzunehmen, ggf. mit der Fakultät, die Pfründe anschließend anderweitig zu vergeben."@de ;
    skos:example "RG I 00219: […] diverse fac.: […] recipiendi resignationem benef. et conferendi aliis […]"@la .

:Pfruendenstatus_Inhabungsmodus a owl:Class ;
    rdfs:label "Pfründenstatus Inhabungsmodus"@de ;
    rdfs:subClassOf :Pfruendenstatus ;
    skos:definition "Der Pfründenstatus Inhabungsmodus ist eine Angabe dazu, ob eine Pfründe regulär oder in besonderer Form, etwa in commendam, innegehabt wird."@de ;
    skos:editorialNote "Die Klasse wird im RG nur selten verwendet und umfasst derzeit das Individual „Kommende“ für die nicht reguläre Inhabung einer Pfründe in commendam."@de .

:Pfruendenvergabe_Objekt a owl:Class ;
    rdfs:label "Pfründenvergabe_Objekt"@de ;
    :stringInRGX "conferendi"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Pfründenvergabe_Objekt bezeichnet einen thematischen Bezugspunkt, auf den sich eine Lizenz oder ein Gnadenerweis bezieht, wenn einer Person die Befugnis eingeräumt wird, kirchliche Pfründen an andere Personen zu vergeben (conferendi)."^^xsd:string,
        "Pfründenvergabe_Objekt bezeichnet einen thematischen Bezugspunkt, auf den sich eine Lizenz oder ein anderer Gnadenerweis bezieht, wenn einer Person die Befugnis eingeräumt wird, kirchliche Pfründen an Personen zu vergeben (conferre)."@de ;
    skos:example "RG I 00029: Albertus ep. Tarbat. S 50 105 (petit div. indulta eligendi confessorem, providendi 2 personis de can. sub expect. preb. etc. privandi adher. Barth. beneficiis eaque aliis conferendi) 50 108 170v 61 6v."@la .

:Pfruendenvorrecht a owl:Class ;
    rdfs:label "Pfründenvorrecht"@de,
        "prerogatio"@la ;
    :stringInRG "prerog."@la ;
    :stringInRGX "antelatio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Ein Pfründenvorrecht ist ein päpstlich gewährtes Vorrecht, das einer Person bei der Erlangung oder Durchsetzung einer Pfründe eine Vorrangstellung gegenüber Konkurrenten verschafft. Es kann insbesondere als prerogatio ad instar pape familiaris, als Fortdauer familiarer Prärogativen in absentia oder als antelatio erscheinen. Prerogatio ad instar pape familiaris gewährt Prärogativen in der Weise eines Papstfamiliaren, häufig zusätzlich zu Expektanzen. Vgl. Bearbeitungshinweise, S. 65. Prerogatio pape familiaris in absentia bezeichnet die Fortdauer solcher Prärogativen bei erwarteter Abwesenheit von der Kurie. Vgl. Bearbeitungshinweise, S. 65. Antelatio verschafft wie die prerogatio eine Vorrangstellung gegenüber Konkurrenten. Vgl. Bearbeitungshinweise, S. 66."@de ;
    skos:editorialNote "Prerogatio ad instar pape familiaris ist nicht mit der Verleihung oder Feststellung eines Familiarstatus gleichzusetzen. Die Form bezeichnet ein Pfründenvorrecht, das Prärogativen in der Weise eines Papstfamiliaren gewährt, ohne dass die betreffende Person dadurch notwendig selbst Papstfamiliar wird."@de ;
    skos:example "RG V 01267: Conradus de Sijp de Huls Conradus (de) Sijp (Sipp, Sippo, Sirp, Supp) (de Huls) cler. Colon. dioc. qui in servitiis pape c. C[hristofero de Sancto Marcello de Vincentia] ep. Cervien. ( supplic. ) a R. cur. se absentare habet de decl. quod suprad. antelatio etiam ad Cristianum Duytsche cler. Colon. dioc. spectat qui similem gr. antelationis obtin. 24. mai. 37 S 336 90r, de ref. c. express. quod d. Cristianus n. cler. Colon. dioc. sed de civit. Colon. est 4. iun. 1437 S 336 93r."@la,
        "de prerog. ad instar fam. pape: RG VI 00031: Adolphus de Hamel al. Curre (Girre) cler. Osnaburg. dioc. de prerog. ad instar fam. pape in assec. gr. expect. de d. 14. iun. 47 3. oct. 1452 S 463 6rs."@la,
        "de prerog. fam. pape in absentia: RG V 05950: Johannes Wauchon subdiac. Leod. dioc., qui p. plures menses se a R. cur. absentare habet de prerog. fam. pape in absentia ratione gr. expect. s.d. 24. apr. 31 12. mart. 1434 S 295 39r."@la,
        "derogatio antelationum: RG V 00416: […] de derog. antelationum […]"@la,
        "derogatio prerogationis fam. pape: RG V 00377: Anselmus Fabri de Breda Anselmus Fabri de Breda cui prov. est de can. c. reserv. preb. eccl. s. Servatii Traiect. Leod. dioc. c. derog. prerog. fam. pape: conc. derog. omn. aliarum prerog. 22. mart. 1434 L 325 137r."@la .

:Pfruendenweitergabe a owl:Class ;
    rdfs:label "Pfründenweitergabe"@de ;
    :stringInRGX "arrendandi"@la,
        "locandi"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"Die unter Sixtus IV. offensichtlich neu eingerichtete Möglichkeit zur (zeitlich befristeten) Weitergabe einer beliebigen Pfründe wird mit Dauer der Befristung angegeben\" (Bearbeitungshinweise, S. 64)"@de ;
    skos:example "RG IV 09700: […] de lic. locandi agros mense ep. […]"@la,
        "RG VIII 00052: […] et de lic. fruct. arrendandi […]"@la .

:Pfund_kleiner_Turnosen a owl:Class ;
    rdfs:label "Pfund kleiner Turnosen"@de,
        "libra Turonensium parvorum"@la ;
    :stringInRG "l. T. p."@la ;
    rdfs:subClassOf :Waehrung ;
    skos:definition "Eine im RG vorkommende Währungseinheit."@de .

:Physik a owl:Class ;
    rdfs:label "Physik"@de ;
    :stringInRGX "phisice"@la ;
    rdfs:subClassOf :Studienfach ;
    skos:definition "Physik ist ein Studienfach bzw. gelehrter Bereich der Naturphilosophie, der sich mit den allgemeinen Prinzipien, Ursachen und Beschaffenheiten natürlicher Dinge sowie des Kosmos befasst. Sie behandelt das, was entstanden ist und entsteht, sofern es im Hinblick auf seine natürlichen Ursachen betrachtet wird. Vgl. S. Donati/A. Speer, „Physik und Naturphilosophie“, in: LexMA 6, Sp. 2111–2117."@de ;
    skos:example "RG 3/235: Amplonius de Berka mag. in med. et art. et ad legendum phisicam in univ. studii Colon. per commun. civit. Colon. deput. disp. super lectura phisice etc. ad vitam l mart. 1414 L 172 240."@la .

:Pleban a owl:Class ;
    rdfs:label "Pleban"@de ;
    :stringInRG "pleb."@la,
        "pleban."@la ;
    :stringInRGX "plebanus"@la ;
    rdfs:subClassOf :Pfarrkirchenamt ;
    skos:definition "Ein Pleban (auch Leutpriester) ist ein Pfarrer, meist der Leiter einer inkorporierten Pfarrkirche. Vgl. RG, Abkürzungsverzeichnis."@de ;
    skos:example "RG VII 00700:  Georgius Stepper de Rottenburg pleb. in Serffertzpruck Herbip. dioc. presens in cur. de prom. in cur. 7 mart. 1458 S 507 97v."@la .

:Plenarablass a owl:Class ;
    rdfs:label "Plenarablass"@de,
        "remissio plenaria"@la ;
    :stringInRG "mort. artic."@la,
        "plen. indulg."@la,
        "rem. plen."@la ;
    rdfs:subClassOf :Ablassart ;
    skos:definition "Ein Plenarablass ist ein vollkommener Ablass, der für eine einzelne Person erwirkt werden kann und alle zeitlichen Sündenstrafen erlässt, die nach der Vergebung der Sündenschuld noch verbleiben. Im untersuchten Material wird er insbesondere auf Grundlage eines Beichtbriefes gewährt, der die Wahl eines Beichtvaters mit entsprechender Absolutionsvollmacht einschließt und oft nach seinem Incipit (z.B. Ex tue devotionis) identifizierbar ist. Vgl. Bearbeitungshinweise, S. 61."@de ;
    skos:example "RG III 00175: Adehildis Ollificis in Kempnicz Misnen. dioc. de rem. plen. 17 nov. 1414 L 161 279v."@la,
        "RG IV 03988: Haubt Marscalcus de Pappenheym Sigismundi regis ac imperii generalis marscalcus ac custos conclavis de mort. artic.; alt. port.; interd.; ante diem; confess.; mort. artic. pro Clara Marscalkin moniali mon. in Zimeren o. Cist. August. dioc.; indulg. pro par. eccl. s. Galli in Pappenheim Eistet. dioc. 25 nov. 1417 S 106 298."@la,
        "facultas indulgendi: RG I 01671: diverse facultates [...] indulgendi 12 personis rem. plen. […]"@la .

:Pluteus_I a owl:Class ;
    rdfs:label "Pluteus (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string ;
    :stringInRG "Plut. 90 sup."@la ;
    rdfs:subClassOf :Bestaende_aus_Florenz ;
    skos:altLabel "Plut.:Florenz, Bibliotheca Laurentiana, Pluteus 90 sup., Cod. 138"^^xsd:string ;
    skos:definition """Pluteus bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band umfasst Briefe von Papst Pius II. aus dem 15. Jahrhundert. (RG VIII S. XLV)"""@de .

:Poenitentiarie a owl:Class ;
    rdfs:label "Pönitentiarie"@de ;
    :stringInRGX "s. penitentiaria"@la ;
    rdfs:subClassOf :Kuriale_Institution ;
    skos:definition "Die Pönitentiarie ist eine kuriale Institution, die mit vom Papst delegierter Kompetenz über Gewissens- und Gnadensachen von Klerikern und Laien entschied und Absolutionen, Dispense, Lizenzen sowie deklaratorische Briefe ausstellte."@de ;
    skos:example "RG V 05859: […] qui tacita disp. sup. def. nat. ( s., s. ) ad recip. ord. et accipiendum unum benef. a s. penitentiaria obtenta […]"@la .

:Politische_Korrespondenz_Martin_V_I a owl:Class ;
    rdfs:label "Politische Korrespondenz Martin V. (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string ;
    :stringInRG "PK"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:definition """Politische Korrespondenz Martin V. bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Der Band wird den Brevenregistern zugeordnet und beinhaltet die Briefe der politischen Korrespondenz Papst Martins V. (RG IV S. VIII)"""@de .

:Praemonstratenser a owl:Class ;
    rdfs:label "Prämonstratenser"@de ;
    :stringInRG "o. Prem."@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Prämonstratenser sind ein religiöser Orden. \"Der Prämonstratenserorden geht auf den Wanderprediger Norbet von Xanten zurück, er führte ab 1120 mit einigen Klerikern und Laien in Prémontré (Nordfrankreich) ein Leben nach dem Vorbild des Evangeliums, der Lehre der Apostel und der Augustinusregel. Es schlossen sich auch Frauen an. Hugo von Fosses, der erste Abt von Prémontré, schuf ab 1128 bis zur Mitte des Jahrhunderts einen festgefügten Orden. In diesem Zusammenhang erfolgte die Auftrennung der Doppelköster in Männer- und Frauengemeinschaften. Gemäß der Verfassung des Prämonstratenserordens bestehen die einzelnen Klöster als weitgehend selbständige Einrichtungen. Zu den wichtigsten Zielen des Ordens gehören die Liturgie und die Seelsorge. Seit 1129 breiteten sich die Prämonstratenser auch in Nord- und Mitteldeutschland aus. Mit etwa 500 Klöstern erreichten die Prämonstratenser um 1200 ihre größte Ausbreitung. Die deutschen Niederlassungen wurden während der Reformation bzw. der Säkularisation aufgehoben. Einige österreichische Klöster blieben bestehen.\" (https://database.factgrid.de/wiki/Item:Q143840)"@de .

:Praesentationsrecht a owl:Class ;
    rdfs:label "Präsentationsrecht"@de ;
    :stringInRG "iur. present."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"[…] Das Präsentationsrecht des Patrons ist die Befugnis, einen geeigneten Kandidaten für die Besetzung rechtsverbindl. vorzuschlagen (Voraussetzungen: Eignung des Kandidaten, Einhaltung bestimmter Fristen, oft Wahl aus Terna[Dreier-]-Vorschlag; der Vorgeschlagene erwirbt ein ius ad rem). […]\" (R. Puza, \"Patronat, -srecht, II. Westen\", in: LexMA 6, Sp. 1809-1810)"@de ;
    skos:example "RG V 08031: […] de conf. d. transl. iur. present. et de transl. d. iur. […]"@la .

:Praezeptor a owl:Class ;
    rdfs:label "Präzeptor"@de ;
    :stringInRG "precept."@la ;
    :stringInRGX "preceptor"@la ;
    rdfs:subClassOf :Klosteramt_Leitung ;
    skos:definition "Ein Präzeptor ist der Vorsteher eines Antoniterklosters."@de ;
    skos:example "RG IV 03451: Gerhardus de Combres preceptor domus hosp. s. Antonii in Briga o. s. Ant. Wratislav. dioc. reservatur preceptoria in provincia Magunt. et Bisunt. 3 ian. 1419 L 205 162."@la,
        "RG IV 12264: Petrus de Amanziaco (Amasia, Amantia) precept. domus s. Anthonii in Alzeya Magunt. dioc. de rem. plen. 13 ian. 1418 S 108 243v."@la .

:Prato_Bibl_Roncioniana_cod_I a owl:Class ;
    rdfs:label "Prato, Bibl. Roncioniana cod. (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG III"^^xsd:string ;
    :stringInRG "R"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Prato ;
    skos:altLabel "Cod. Bibl. Roncioniana in Prato (Toscana)"^^xsd:string ;
    skos:definition """Prato, Bibl. Roncioniana cod. bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Serie beinhaltet hauptsächlich Abrechnungen verschiedener Bullen. Einzelne Teile gehören zu den Lektionenregistern, den Expeditionsregistern oder auch zur Serie Introitus et Exitus. (RG III S. 12)"""@de .

:Presidenza_delle_Strade_I a owl:Class ;
    rdfs:label "Presidenza delle Strade (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string ;
    :stringInRG "Presidenza delle Strade, reg. 2"@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma, Achivio della Presidenza delle Strade n. 2, 151 vol."^^xsd:string ;
    skos:definition """Presidenza delle Strade bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Serie umfasst Strafregister der römischen Presidenza delle Strade. (RG IX S. LIII)"""@de .

:Priester a :Hoehere_Weihegrade,
        owl:NamedIndividual ;
    rdfs:label "Priester"@de ;
    :stringInRG "presb."@la ;
    skos:definition "Ein Priester ist ein Kleriker mit Priesterweihe, dem durch die Weihe geistliche Amtsgewalt übertragen wird und der insbesondere zur Seelsorge und zur selbständigen Feier des eucharistischen Gottesdienstes befähigt ist. In Außen- und Filialkirchen übernahmen Priester seit der Frühzeit Aufgaben der Pfarrseelsorge; bei Abwesenheit des Bischofs oder Vakanz des Bischofsamtes konnten ihnen auch Leitungsaufgaben in der Diözese zufallen. Vgl. Pototschnig, „Priester“, in: LexMA 7, Sp. 203–205; Plöchl I, S. 64."@de ;
    skos:editorialNote "Kombinationen aus Kleriker- oder Weihegradangabe und Diözese, z. B. cler. Colon. dioc., acol. Colon. dioc., subdiac. Colon. dioc., diac. Colon. dioc. oder presb. Colon. dioc., bezeichnen im RG-Kontext die Inkardination, also die Diözese, in der der Kleriker den genannten Grad empfangen hat; sie bezeichnen nicht notwendig seinen aktuellen Aufenthalts-, Amts- oder Wirkungsort."@de .

:Prior a owl:Class ;
    rdfs:label "Prior"@de ;
    :stringInRGX "prior"@la ;
    rdfs:subClassOf :Klosteramt_Leitung ;
    skos:definition "Ein Prior ist in klösterlichen Gemeinschaften der dem Abt nachgeordnete stellvertretende Leiter eines Klosters. Im Stiftswesen kommt der Begriff nur selten vor. Vgl. de Vogüé, „Prior“, in: LexMA 7, Sp. 216–217; Felten, „Priorat“, in: LexMA 7, Sp. 217–218."@de ;
    skos:example "RG V 00336: Andreas de Tosonibus (Tonsonibus) prior mon. s. Sophie Paduan. o. s. Aug., nuntius pape constit. collect. in patriarchatibus Aquileg. et Graden. 9. mart. 1432 V 381 102v–104v."@la .

:Priorat a owl:Class ;
    rdfs:label "Priorat"@de ;
    :stringInRGX "prioratus"@la ;
    rdfs:subClassOf :Kloster ;
    skos:definition "Ein Priorat ist ein Kloster, das von einem Prior geleitet wird und nicht den Rang einer Abtei besitzt. Rechtlich kann es als einfaches Priorat vollständig von seinem Gründungskloster abhängig sein oder als Konventualpriorat ein finanziell und organisatorisch autonomes Kloster sui iuris bilden, ohne zur Abtei erhoben zu sein. Vgl. Dominicus M. Meier, „Priorat“, in: LThK 8, Sp. 598."@de ;
    skos:example "RG IV 05084: Henricus de Seyn prior prioratus Montis s. Remigii o. s. Ben. Magunt. dioc. de com. gen. subdiac. de n. prom. ad ord. 23 oct. 1420 S 147 183v."@la .

:Priorin a owl:Class ;
    rdfs:label "Priorin"@de ;
    :stringInRGX "priorissa"@la ;
    rdfs:subClassOf :Klosteramt_Leitung ;
    skos:definition "Eine Priorin ist in klösterlichen Gemeinschaften die der Äbtissin nachgeordnete stellvertretende Leiterin eines Klosters."@de ;
    skos:example "RG V 00890: Bunna Colon. dioc. priorissa et conv. monial. inclusarum in B. can. reg. o. s. Aug. necnon Bela de Schonenbergh, Catherina de Lyzekerke, Beatrix, antiqua Bela filia Johannis de Suzato, Margareta de Kempis, Druda de Molneheym et soror Mintha, Martha d. mon.: de lic. elig. confess. 29. iul. 1434 S 297 52v."@la .

:Privileg a owl:Class ;
    rdfs:label "Privileg"@de ;
    :stringInRG "privil."@la ;
    :stringInRGX "privilegium"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Ein Privileg ist eine päpstliche Urkundenform zur dauerhaften Regelung oder Bestätigung von Rechten und Begünstigungen. Päpstliche Privilegien sind seit Hadrian I. (772–795) als eigene Urkundenform bekannt; im 14. Jahrhundert kommen sie nur noch sporadisch vor, weil ihre Funktion zunehmend von litterae, Bullen und Konsistorialbullen übernommen wird. Vgl. Th. Frenz, „Privileg(ien), I. Urkundenwesen, 2. Päpstliche Privilegien“, in: LexMA 7, Sp. 225."@de ;
    skos:example "RG IV 00107: Albertus Braschuwitz (Braschiwitz) cler. Halberstad. de mil. gen.: de privil. curial. in absentia 9 mai. 1427 S 213 255r."@la .

:Professor a owl:Class ;
    rdfs:label "Professor"@de ;
    :stringInRG "prof."@la,
        "profes."@la ;
    :stringInRGX "professor"@la ;
    rdfs:subClassOf :Beruf ;
    skos:definition "Ein Professor ist eine Person mit akademischem Grad, die mit schulischer oder universitärer Lehrtätigkeit befasst ist oder war und der eine besondere intellektuelle Kompetenz in einer Disziplin zugeschrieben wird. Der Begriff steht im Mittelalter in enger Nähe zu magister und doctor und wurde besonders für graduierte Lehrende der Rechtswissenschaft, daneben auch für Magister anderer Disziplinen wie Grammatik, Medizin oder Theologie verwendet. Vgl. J. Verger, „Professor“, in: LexMA 7, Sp. 241."@de ;
    skos:editorialNote "Die Abkürzung prof. ist im RG mehrdeutig. Sie kann für „professor“ stehen, aber auch für professus bzw. professa, also für Personen, die beim Eintritt in ein Kloster die Profess abgelegt haben."@de ;
    skos:example "Professor der Theologie:  RG V 06995: ( fr. ) Nicolaus de Duvelandia Traiect. dioc., theol. profes., o. fr. pred. Nicolaus de Blanis: fit penitentiarius in basilica s. Petri s.d. Indice 556 Gar. 113 Chiese di Roma 2 131v."@la .

:Propst a owl:Class ;
    rdfs:label "Propst"@de ;
    :stringInRG "prep."@la,
        "prepos."@la ;
    :stringInRGX "prepositus"@la ;
    rdfs:subClassOf :Stiftsamt_Leitung ;
    skos:definition "Ein Propst ist ein kirchlicher Amtsträger, der ursprünglich als Stellvertreter eines Abts, später auch als Vorsteher kleinerer Klöster bezeichnet wurde und im Kanonikerwesen meist den ersten Dignitär eines Dom- oder Stiftskapitels bezeichnet. Als Dom- oder Stiftspropst steht er an der Spitze des Kapitels und ist besonders mit der Verwaltung der Güter verbunden; daneben kann der Titel auch Vorsteher von Chorherrenstiften sowie bestimmte Kapläne oder Pfarrer an ehemaligen Kloster- oder Stiftskirchen und größeren Pfarreien bezeichnen. Vgl. Johann Hirnsperger, „Propst“, in: LThK 8, Sp. 642; A. de Vogüé, „Propst“, in: LexMA 7, Sp. 264."@de ;
    skos:example "RG VI 00098: Albertus Osen prep. eccl. Lubic. oblig. sup. annat. par. eccl. s. Petri de Brantonico Veronen. dioc. (8 m. arg. ) ( n. habuit possessionem) 8. dec. 1447 K 1232 16v-18v."@la .

:Propstei a owl:Class ;
    rdfs:label "Propstei"@de ;
    :stringInRGX "mon. montis s. Johannis Magunt. dioc."@la ;
    rdfs:subClassOf :Kloster ;
    skos:definition "Eine Propstei ist ein Kloster oder Stift, das von einem Propst geleitet wird."@de ;
    skos:editorialNote "Der Begriff „Propstei“ ist mehrdeutig. Neben der Propstei als Unterart eines Klosters gibt es Verwendungen von „Propstei“ für das Amt eines Propstes, etwa an einem Stift oder, in einigen östlichen Gebieten, für ein von einem Propst geleitetes Archidiakonat."@de ;
    skos:example "RG VI 01780: motu pr. de prepos. mon. montis s. Johannis Magunt. dioc. o. s. Ben. e. m. op. Fulden . Herbip. dioc. a mon. Fulden . o. s. Ben. dependentis"@la .

:Protonotar a owl:Class ;
    rdfs:label "Protonotar"@de,
        "protonotarius"@la ;
    :stringInRGX "protonotarius"@la ;
    rdfs:subClassOf :Kuriennotar ;
    skos:altLabel "notarius apostolici"@la,
        "notarius noster"@la ;
    skos:definition "Ein Protonotar ist ein Kanzleinotar der päpstlichen Kurie, für den im 15. Jahrhundert zur Unterscheidung von anderen kurialen Notaren die außeramtliche Bezeichnung protonotarius üblich wurde. Die sechs eigentlichen Protonotare wurden als protonotarii participantes bezeichnet, weil nur sie an den Einkünften teilhatten und ein Kollegium bildeten; daneben gab es weitere Notare, die den Titel nur ehrenhalber führten, ohne in der Kanzlei tätig zu sein. Vgl. Thomas Frenz, „Notarius“, in: LexMA 6, Sp. 1275–1276; Thomas Frenz, „Kanzlei, Kanzleivermerke, Geschäftsgang in der päpstlichen Kanzlei“ (Vortrag? https://www.geku.uni-passau.de/fileadmin/dokumente/fakultaeten/geku/lehrstuehle/frenz/reden/KanzleiUndKanzleivermerke.pdf)."@de ;
    skos:example "RG 2/9402: Roterus de Balhorn mag. not. et officium cancellarie regens pape protonotarius: iurat offic. locumtenentie seu regentis cancellarie 19 ian. 1413 Arm. XXXIV 4 87."@la .

:Provision_si_neutri a owl:Class ;
    rdfs:label "Provision si neutri"@de ;
    :stringInRG "prov. si neutri"@la ;
    rdfs:subClassOf :Pfruendenvergabe ;
    skos:definition "Eine Provision si neutri ist eine besondere Form der nova provisio, die bei einem laufenden Pfründenprozess erbeten wird und für den Fall gelten soll, dass sich im Verfahren ergibt, dass keinem der beiden Prozessgegner ein Recht an der strittigen Pfründe zukommt. In diesem Fall soll der Supplikant päpstlich mit der Pfründe providiert werden. Im RG werden dabei regelmäßig die Prozessinstanz, der Gegner und der Prozessgegenstand genannt; gegebenenfalls wird außerdem angegeben, auf welche Weise der Supplikant die Pfründe zuvor erworben hatte. Vgl. Bearbeitungshinweise, S. 47f."@de ;
    skos:example "RG IV 00007: Achacius de Tierna vic. par. eccl. s. Stephani in Kuchpergh supra Wragam Patav. dioc. prov. si neutri de can. et preb. Patav. vac. p. o. Symonis Sigenhaimer sup. quib. litig. contra Johannem de Hamelburgh presb. coram Johanne Sindra officiali Patav. 29 apr. 1423 L 235 105v."@la .

:Provision_si_nulli a owl:Class ;
    rdfs:label "Provision si nulli"@de ;
    :stringInRG "prov. si nulli"@la ;
    rdfs:subClassOf :Pfruendenvergabe ;
    skos:definition "Eine Provision si nulli ist eine der Provision si neutri entsprechende bedingte Provision bei einem laufenden Pfründenprozess, in dem der Supplikant gegen mehrere Gegner prozessiert. Sie soll für den Fall gelten, dass keinem der Prozessgegner ein Recht an der strittigen Pfründe zukommt. Im RG werden die mehreren Gegner nach contra aufgereiht, auch wenn sie bei Prozessen mit mehreren Instanzen nicht von Anfang an beteiligt waren. Vgl. Bearbeitungshinweise, S. 48."@de ;
    skos:example "RG V 00090: Albertus Berhals de prov. si nulli de vicar. in par. eccl. b. Marie Lubic. (4 m. arg. ) vac. p.o. Nicolai Limforde sup. qua litig. contra Andream Georgii et Hinricum Wildeshusen; n.o. prov. de vicar. in par. eccl. s. Willehadi Staden. Bremen. dioc. (4 m. arg. ) et disp. sup. def. nat. ( c., s. ) 15. febr. 1432 S 275 76rs."@la .

:Prozessausgang_bei_dem_keiner_Recht_bekommt a owl:Class ;
    rdfs:label "Prozessausgang, bei dem keiner Recht bekommt"@de ;
    rdfs:subClassOf :Regulaerer_Prozessausgang ;
    skos:definition "\"Prozessausgang, bei dem keiner Recht bekommt\" bezeichnet einen regulären Prozessausgang, bei dem weder dem Kläger noch dem Beklagten Recht zugesprochen wird."@de ;
    skos:editorialNote "Nur in diesem Fall werden die Provisionen si neutri, si nulli, surrogatio ad ius wirksam."@de .

:Prozessausgang_zugunsten_des_Beklagten a owl:Class ;
    rdfs:label "Prozessausgang zugunsten des Beklagten"@de ;
    rdfs:subClassOf :Regulaerer_Prozessausgang ;
    skos:definition "\"Prozessausgang zugunsten des Beklagten\" bezeichnet einen regulären Prozessausgang, bei dem das Gericht die Ansprüche des Beklagten ganz oder überwiegend bestätigt."@de .

:Prozessausgang_zugunsten_des_Klaegers a owl:Class ;
    rdfs:label "Prozessausgang zugunsten des Klägers"@de ;
    rdfs:subClassOf :Regulaerer_Prozessausgang ;
    skos:definition "\"Prozessausgang zugunsten des Klägers\" bezeichnet einen regulären Prozessausgang, bei dem das Gericht die Ansprüche des Klägers ganz oder überwiegend bestätigt."@de .

:Publikation_Zensurstrafe a owl:Class ;
    rdfs:label "Publikation_Zensurstrafe"@de ;
    :stringInRGX "censuras publicandi"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Publikation_Zensurstrafe bezeichnet einen thematischen Bezugspunkt, auf den sich eine Lizenz oder ein anderer Gnadenerweis bezieht, wenn die Veröffentlichung oder Verkündung kirchlicher Zensurmaßnahmen (z. B. Exkommunikationen) erlaubt wird."@de ;
    skos:example "RG IV 01578: Colonia civitas o. s. Ben. : de capit. provinciali, pecuniis pro visit. abb., lic. censuras publicandi, absol. a reserv. 19 iun. 1420 S 143 296r."@la .

:Quittungsregister_I a owl:Class ;
    rdfs:label "Quittungsregister (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VIII"^^xsd:string ;
    :stringInRG "Q"@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale I: Quittantiae"^^xsd:string,
        "Archivio di Stato, Liber Quittantiarum 1"^^xsd:string,
        "Archivio di Stato di Roma, Fondo Camerale I, Quietanze per comuni o minuti servizi"@la ;
    skos:definition """Quittungsregister bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Register enthalten Abschriften von Quittungen des Kämmerers, des Thesaurars (Schatzmeister) sowie deren jeweiligen Stellvertreter. Diese dokumentieren die Einzahlung und Remission von Annaten sowie Taxen für Lizenzen, Fakultäten, Dispense und Ähnliches, ebenso wie Abrechnungen mit Kammerkollektoren. (RG VIII S. XLV f.)"""@de .

:Ratsherr a owl:Class ;
    rdfs:label "Ratsherr"@de ;
    :stringInRGX "consul"@la ;
    rdfs:subClassOf :Kommunale_Aemter ;
    skos:definition "Ein Ratsherr ist ein Mitglied des städtischen Rates und damit Träger kommunaler Leitungs-, Verwaltungs- oder Beratungsgewalt. Vgl. Heinig, „Rat“, in: LexMA 7, Sp. 451–453."@de ;
    skos:example "Beda Cunradi civis et consul Wratislav. et Hedwigis uxor interd. 26 mart. 1427 L 273 193v."@la .

:Reduktion a owl:Class ;
    rdfs:label "Reduktion"@de,
        "reductio"@la ;
    :stringInRGX "de reductione"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Reduktion bezeichnet einen Gnadenerweis, durch den eine bestehende Verpflichtung, etwa eine zu zahlende Pensionszahlung, herabgesetzt wird."@de ;
    skos:editorialNote """Bezieht sich auf Objekte:
- Rentenzahlung"""@de ;
    skos:example "Nicolaus Stertzen rect. par. eccl. s. Nicolai e. m. Wratislav. referens quod quond. Nicolao Brieger de par. eccl. s. Nicolai e. m. Wratislav. vac. p. resign. in manibus pape Johannis Steinkeller prov. et d. Johanni pens. ann. 24 fl. auri ung. p. d. Nicolaum persolv. assign. fuerat et quod ipse d. pens. ann. persolv. n. val.: de reductione d. pens. ad 3. partem veri val."@la .

:Referendar a owl:Class ;
    rdfs:label "Referendar"@de ;
    :stringInRG "refer."@la ;
    :stringInRGX "referendarius pape"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Referendar ist ein päpstlicher Kanzleibediensteter, der seit dem 14. Jahrhundert Suppliken prüfte und zur Signatur vorbereitete. Ursprünglich wurden Referendare als besondere Vertrauenspersonen des Papstes formlos und in beliebiger Zahl ernannt; unter Alexander VI. erhielten sie eine festere Organisation in der Signatura, deren Abteilungen als Signatura gratiae und Signatura iustitiae unterschiedliche Materien behandelten. Vgl. Th. Frenz, „Referendar“, in: LexMA 7, Sp. 541–542."@de ;
    skos:example "RG III 01686: Nicolaus Hoefman (Hofeman) laic. Magunt. dioc. ep. Merseburg.: fit referendarius pape 28 ian. 1415 DC 3 12."@la,
        "RG VII 00043: Albertus Cock (Coci) cler. Bremen. mag. Johannis Rode not. ap. et refer. ac litt. ap. correctoris fam. abbrev.: de exten. gr. expect.; fiat c. privil. ad instar fam. refer. ap. 3 nov. 1457 S 505 92vs."@la .

:Regens_der_Kanzlei a owl:Class ;
    rdfs:label "Regens der Kanzlei"@de ;
    :stringInRGX "offic. locumtenentie seu regentis cancellarie"@la,
        "officium cancellarie regens"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Der Regens der Kanzlei ist der Stellvertreter des Vizekanzlers in der päpstlichen Kanzlei. Er wurde zunächst nur bei Bedarf vom Vizekanzler oder Papst ernannt; seit dem späten 15. Jahrhundert wurde das Amt ständig. Vgl. Th. Frenz, „Regens cancellariam“, in: LexMA 7, Sp. 563."@de ;
    skos:example "RG II 09402: Roterus de Balhorn mag. not. et officium cancellarie regens litt. passus 8 oct. 1409 V 337 127. pape protonotarius: iurat offic. locumtenentie seu regentis cancellarie 19 ian. 1413 Arm. XXXIV 4 87."@la .

:Registeramt a owl:Class ;
    rdfs:label "Registeramt"@de ;
    :stringInRGX "off. registrature litt. ap."@la ;
    rdfs:subClassOf :Kuriale_Institution ;
    skos:definition "Das Registeramt ist eine kuriale Institution, der die Eintragung päpstlicher Schreiben in die Kommunregister und damit der abschließende Schritt ihrer Expedition oblag. Funktional gehörte es zur Kanzlei, war wegen der Registergelder jedoch organisatorisch der Apostolischen Kammer unterstellt; nach Zahlung der Registergebühren konnte die ausgefertigte Urkunde im Registeramt an die Partei ausgehändigt werden. Vgl. RG 3, S. 23*, 25*, 26*."@de ;
    skos:example "RG I 01071: Henricus Bayler (Beyler, Bailler) [… ] can. Constant. litterarum ap. scriptor: prov. de off. registrature litt. ap. 25 oct. 1379 A 221 282 v."@la .

:Registrator a owl:Class ;
    rdfs:label "Registrator"@de ;
    :stringInRGX "registrator"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Registrator ist ein kurialer Amtsträger, dem die Registrierung päpstlicher Urkunden beziehungsweise die Aufsicht über das Registerwesen oblag. Ob die Register von Taxatoren, Lektoren, clerici litterati in der Bullarie, einem Familiaren des Registrators oder im Registeramt geführt wurden, bleibt nach RG 3 zweifelhaft; sicher ist, dass der Registrator in den Lektionenregistern eine spezifizierte Übersicht über die einzunehmenden Bullen- und Registergelder besaß. Die beiden registratores litterarum apostolicarum beziehungsweise magistri registri litterarum apostolicarum waren angesehene Persönlichkeiten, meist Bischöfe; für die Schreibarbeiten in den Registerbänden standen besondere Registerschreiber zur Verfügung. Vgl. RG 3, S. 22*–23*."@de ;
    skos:example "RG VII 00384: Conradus Jacobi de Montepolitiano decr. doct. litt. ap. registrator prov. motu pr. de can. eccl. b. Marie ad Gradus Magunt. c. reserv. preb. et dign. necnon benef. ad coll. prep. etc. eccl. s. Victoris e. m. Magunt. 20 apr. 1455 L 519 224r-- 226v."@la .

:Regularkanoniker a owl:Class ;
    rdfs:label "Regularkanoniker"@de,
        "canonicus regularis"@la ;
    :stringInRG "can. reg."@la ;
    rdfs:subClassOf :Kanoniker ;
    skos:definition "Ein Regularkanoniker ist ein Kanoniker, der sich seit der Gregorianischen Reform einer strengeren gemeinschaftlichen Lebensordnung unterwarf, die über die Aachener Regel von 816 hinausging. Kennzeichnend waren der Verzicht auf persönlichen Besitz, die Bewahrung oder Wiederherstellung der vita communis, ein bescheidenerer Lebensstil der Gemeinschaft und ein intensiverer liturgischer Dienst. Regularkanoniker näherten sich in ihrer Lebensform dem Mönchtum an, blieben aber Kanoniker mit eigener, vom Mönchtum unterschiedener geistlicher Tradition. Vgl. R. Schieffer, „Regularkanoniker“, in: LexMA 7, Sp. 608."@de ;
    skos:example "RG VIII 04732 - Paulus Buse decr. doct. , prep. eccl. s. Mauricii in Hallis can. reg. o. s. Aug. Magdeburg. dioc.de indulg. 7 an. c. lic. deput. confess. 17. decb. 1461 S 548 54rss."@la .

:Reichsstadt a owl:Class ;
    rdfs:label "Reichsstadt"@de ;
    rdfs:subClassOf :Stadt ;
    skos:definition "\"[Reichsstädte] stellen wie die von ihnen zu unterscheidenden Freien Städte einen bes. Typus der dt. Stadt- und Verfassungsgesch. dar, insofern sich diese ursprgl. kgl. Städte der Stauferzeit im Zuge der Ausgestaltung ihrer Ratsverfassung […] unterschiedl. weit von der direkten Stadtherrschaft des Kg.s emanzipierten und ein so hohes Maß an Freiheiten […] und fakt. Autonomie gewannen, daß sie um 1500 eine - nicht gleichberechtigte - Mitwirkung an den ständ. Reichsgremien […] erlangten.\" (Paul-Joachim Heinig, \"Reichsstädte\", in: LexMA 7, Sp. 637–639)."@de .

:Rentenzahlung a owl:Class ;
    rdfs:label "Rentenzahlung"@de ;
    :stringInRG "pens."@la ;
    :stringInRGX "pensio"@la ;
    rdfs:subClassOf :Einkuenfte ;
    skos:definition """"Rente (aus einer Pfründe)" (RG Bearbeitungshinweise, S. 28)

"Eine Resignation kann eine reine Verzichtleistung sein, sie kann aber auch mit der Gewährung einer „Pension“ verbunden sein. Die Gewährung einer pensio wird unterschiedlich im Rep. Germ. ausgedrückt, je nachdem ob (1) nur derjenige die Supplik einreicht, der die frei werdende Pfründe erhält, oder ob (2) beide, der Verzichtleistende (meist an erster Stelle!) und der Erwerber der Pfründe supplizieren" (RG Bearbeitungshinweise, S. 43)

"Bemerkungen
Zu (1) u. (2): Im Unterschied zum Pfründwert wird der Wert der pensio nicht in
runde Klammern gesetzt. Pfründwert und pensio können in verschiedenen „Geldwährungen“ ausgedrückt werden. Zu achten ist darauf, ob im Genehmigungsvermerk eine Einschränkung erfolgt, die aufzunehmen ist, z. B.:
Conc. de pens. 3. partis
Zu (2): Wird in S die Pension über die Früchte derselben Pfründe gewährt, auf die der Begünstigte gerade verzichtet, so wird dies nicht erwähnt, es genügt die o. a. Kurzform (1). Wird jedoch die Pension aus den Früchten einer anderen Pfründe (bzw. zusätzlich) gewährt, so wird dieser Passus mit aufgenommen:
... et de assign. d. Alberto pens. ann. 20 fl. adc. sup. fruct. d. par. eccl. et 4 fl. adc. sup. fruct. benef. ad alt. b. Marie in par. eccl. O. B. dioc. quam d. G. obtin.
Gelegentlich wird angeordnet, wo die pensio zu bezahlen sei:
... et de assign. d. Johanni pens. 18. fl. renen. in civit. Patav. p. d. Petrum persolvendam
Nicht aufgenommen wird der jährliche Zahlungstermin.
Wird bei einer Resignation keine pensio gewährt, so ist noch folgende Besonderheit im Rep. Germ. zu beachten. Auch in den Fällen, wo beide, Verzichtleistender wie Empfänger der frei werdenden Pfründe, als Bittsteller erscheinen, wird das Regest im Rep. Germ. so formuliert, als ob nur der Empfänger der frei werdenden Pfründe bittet, also:
Heinricus D. ...: de par. eccl. in Erwitte Colon. dioc. (66 fl. adc.) vacat. p. resign. Johannis N.
Hierfür spricht nicht nur das Prinzip der Kürze. Diese Supplik bleibt beim Verzichtleistenden ohne Folgen, während beim Empfänger noch Bullenregistereintrag, Annatenverpflichtung, Zahlung der Annaten etc. zu erwarten sind.
Das RG unterscheidet nicht zwischen „cessio“ und „resignatio“."  (RG Bearbeitungshinweise, S. 44)"""@de ;
    skos:example """cassatio pensionis:

RG VI 04687: […] de cass. pensionis 80 fl. Renen. sup. fruct. vic. par. eccl. in Ravenspurg Constant. dioc. Henrico Lantz assign.[…]"""@la,
        """reductio pensionis:

RG IX 01946: […] c. reductione d. pens. 200 fl. renen. ad 50 fl. papales […]"""@la,
        """reservatio pensionis:

(1) Heinricus D. ...: de par. eccl. in Erwitte Colon. dioc. (66 fl. adc.) vacat. p. resign. Johannis N. c. reserv. pens. ann. 30 fl. renen."""@la,
        """reservatio pensionis:

(2) Jacobus de Cham (Echan, Cain) cler. Constant. dioc. ... et Jacobus Valdenburg can. eccl. ss. Felicis et Regule abbatie nunc. op. Thuricen. Constant. dioc.: de adm. resign. d. Jacobi Valdenburg et de prov. d. Jacobo de Cham de d. can et preb. (8 m. arg.) et de assign. d. Jacobo Valdenburg pens. ann. 6 m. sup. fruct. d. can. et preb..."""@la,
        """translatio pensionis:

RG V 02320: […] de transl. cuiusdam pens. 31 fl. adc. quam ipse G. percipit de altera portione par. eccl. de Dixmunda Morinen. dioc. in personam d. Cuntzonis [de Zwolla] in compensam cuiusdam gr. Eugenii IV. eidem ep. facte de d. can. et preb. etc. retin. in commendam usque ad pacificam possess. episc. O."""@la .

:Reservatsfall a owl:Class ;
    rdfs:label "Reservatsfall"@de ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Reservatsfälle sind Rechtsfälle, die nur von einem Bischof bzw. Abt bzw. vom Papst entschieden werden durften. Die reservierten Falltypen wurden in Listen festgehalten (casus papales et episcopales et abbatiales)."@de .

:Reservierung a owl:Class ;
    rdfs:label "Reservierung"@de,
        "reservatio"@la ;
    :stringInRG "reserv."@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Reservierung ist ein päpstlicher Gnadenerweis, durch den eine kirchliche Pfründe für einen bestimmten Petenten vorbehalten wird, ohne dass damit zwingend ihre spätere tatsächliche Verleihung verbunden ist."@de ;
    skos:editorialNote """Bezieht sich auf Objekte:
- Patronatsrecht
- Einkünfte

Andere:
- Kirchliches_Amt"""@de ;
    skos:example "RG VI 02814: […] de reserv. can. et preb. […]"@la .

:Residenzpflicht a owl:Class ;
    rdfs:label "Residenzpflicht"@de ;
    :stringInRG "resid."@la ;
    :stringInRGX "residentia"@la ;
    rdfs:subClassOf :Pfruendenpflicht ;
    skos:definition "Die Residenzpflicht ist die Verpflichtung eines Klerikers, am Ort seiner Pfründe zu residieren; von ihr konnte dispensiert werden, insbesondere damit der Kleriker trotz Nichtresidenz Einkünfte aus bestehenden oder künftig zu erwerbenden Pfründen beziehen konnte. Vgl. RG Bearbeitungshinweise, S. 63."@de ;
    skos:example "RG I 00089: […]  lic. percipiendi fructus in abs. […]"@la,
        "RG I 00967: […] m. legationis disp. residendi in curia ad percipiendum servitium, census et visit. […]"@la,
        "RG I 00979: […] lic. fructus percipiendi […]"@la,
        "RG II 00344: […] disp. sup. residentia (de m. Lamperti ep. Bamberg. Romam profectus est) […]"@la,
        "RG IV 01726: […] de n. prom. ad ord. et n. resid. ad quinquennium […]"@la,
        "RG IV 06153: […] de disp. sup. n. resid. in benef. Remen. dioc. […]"@la,
        "RG VI 00659: Caspar Wanner presb. August. dioc. de lic. n. resid. in benef. ad alt. s. Stephani in par. eccl. b. Marie op. Memmingen August. dioc. (4 m. arg. ) 29. dec. 53 S 470 107vs, ref. 10. ian. 54 S 470 134v, L 487 12v l. b. febr. 1454 T 8 52v."@la,
        "RG VIII 00052: […] de fruct. percip. in absentia […]"@la .

:Resignationes_I a owl:Class ;
    rdfs:label "Resignationes (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "R"@la,
        "Resign."@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio segreto Vaticano, Resignationes"^^xsd:string ;
    skos:definition """Resignationes bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Serie umfasst Register, welche die mit Zustimmung der Kurie vorgenommenen Veränderungen im Besitzstand einzelner Benefizien dokumentieren. Davon waren auch die höchsten Ränge der kirchlichen Hierarchie nicht ausgenommen. (Hermann Diener 1971 S. 354)"""@de ;
    skos:editorialNote """R (RG VII, RG VIII)
Resign. (RG IX, RG X)"""^^xsd:string .

:Rheinischer_Gulden a owl:Class ;
    rdfs:label "Rheinischer Gulden"@de,
        "florenus renensis"@la ;
    :stringInRG "fl. renen."@la,
        "renen. fl."@la ;
    rdfs:subClassOf :Gulden ;
    skos:definition "Eine im RG vorkommende Währungseinheit."@de .

:Richter a owl:Class ;
    rdfs:label "Richter"@de ;
    :stringInRGX "iudex"@la ;
    rdfs:subClassOf :Rechts-_und_Beurkundungsaemter ;
    skos:definition "Ein Richter ist ein weltlicher Amtsträger, der ein Gericht leitet, das Verfahren führt, die Urteiler zur Urteilsabgabe auffordert, das Urteil verkündet und für die Durchsetzung des Rechts zuständig ist. In der mittelalterlichen deutschen Gerichtsverfassung war der Richter grundsätzlich von den Urteilern bzw. Schöffen unterschieden und zunächst nicht selbst an der Urteilsfindung beteiligt; dadurch ist er vom selbsturteilenden geistlichen Richter (Offizial) abzugrenzen. Seit der Mitte des 14. Jahrhunderts trat daneben auch an weltlichen Gerichten der selbsturteilende Richter auf. Seine Gerichtsgewalt erhielt der Richter in der Regel durch einen besonderen Rechtsakt vom jeweiligen Inhaber der Gerichtshoheit. Vgl. Drüppel, „Richter“, in: LexMA 7, Sp. 833–835."@de .

:Ritter a owl:Class ;
    rdfs:label "Ritter"@de,
        "miles"@la ;
    :stringInRG "mil."@la ;
    :stringInRGX "miles"@la ;
    rdfs:subClassOf :Sozialer_Stand ;
    skos:definition "Ein Ritter ist ein bewaffneter Krieger von adligem oder ritterbürtigem Stand."@de ;
    skos:example "RG 8/4415: Nicolaus Cavileti can. Meten. p. patron. laic. < Johannem Baldoche mil. civ. Meten.> present. ad perp. capn. ad alt. s. Bartholomei in par. eccl. s. Sulpitii Meten. vac. p. resign. < Andrieti Gerardini presb.> c. reserv. eidem certam partem fruct. de abol. inhabil. et absol. a labe simonie 2. mai. 1461 S 538 294rs., V 505 130rs."@la .

:Ritterfraeulein a owl:Class ;
    rdfs:label "Ritterfräulein"@de ;
    :stringInRGX "domicella"@la ;
    rdfs:subClassOf :Sozialer_Stand ;
    skos:altLabel "Stiftsdame"@de ;
    skos:definition "Ein Ritterfräulein ist eine junge oder unverheiratete Frau ritterbürtigen oder niederadligen Standes, die lateinisch als domicella bezeichnet werden kann. Vgl. „domicella“, in: MLW, Bd. 3, Sp. 943."@de ;
    skos:example "RG VI 00022: Alheyda de Erpach nob. mul. domicella Magunt. dioc. rem. plen. 7. dec. 50 L 462 243v, l.b. dec. 1450 T 7 97r."@la .

:Roemische_Kaiserin a owl:Class ;
    rdfs:label "Römische Kaiserin"@de ;
    :stringInRGX "R. imperatrix"@la ;
    rdfs:subClassOf :Kaiserin ;
    skos:definition "Die Kaiserin von Rom bezeichnet die Gemahlin eines römischen Kaisers, die den kaiserlichen Titel aufgrund der Ehe mit dem Kaiser trägt und selbst keine eigenständige kaiserliche Herrschaft ausübt."@de ;
    skos:example "RG VIII 00818: […] supplic. Leonora Romanorum imperatrice de lic. elig. confess. c. plen. rem. et commutatione votorum […]"@la,
        "RG VIII 01079: Erhardus Pisc(h)atoris presb., Friderici R. I. ac Leonore imperatricis cap. commensalis […]"@la,
        "RG VIII 04006: Lyanora (Leonora) R. imperatrix breve quo gratie aguntur […]"@la .

:Roemischer_Kaiser a owl:Class ;
    rdfs:label "Römischer Kaiser"@de,
        "Romanorum Imperator"@la ;
    :stringInRG "R. I."@la ;
    rdfs:subClassOf :Kaiser ;
    skos:definition "Der römische Kaiser ist der Träger der kaiserlichen Würde im Heiligen Römischen Reich, dessen Herrschaftsanspruch in der Tradition des römischen Imperiums stand und seit Otto I. mit dem deutschen Königtum sowie später mit der Trias Deutschland, Italien und Burgund verbunden war."@de .

:Rota a owl:Class ;
    rdfs:label "Rota"@de ;
    :stringInRG "pal."@la,
        "palat."@la ;
    :stringInRGX "Rota"@la,
        "palatii ap."@la ;
    rdfs:subClassOf :Kuriale_Institution ;
    skos:definition "Die Rota, auch Audientia sacri palatii, ist ein Gerichtshof der päpstlichen Kurie, der seit dem 13. Jahrhundert Rechtsstreitigkeiten entschied, die nicht vom Papst selbst, von Kardinälen oder von delegierten Richtern behandelt wurden, aber dennoch direkt an der Kurie entschieden werden sollten. Zu ihren Aufgaben gehörten insbesondere Streitigkeiten um päpstliche Benefizienverleihungen. Vgl. G. Dolezalek, „Audientia sacri palatii“, in: LexMA 1, Sp. 1193–1194."@de ;
    skos:example "RG II 09261: […] serv. in palat. ap. […]"@la,
        "RG IX 00232: […] qui litig. desup. in Rota […]"@la .

:Rota_Miscellanea_I a owl:Class ;
    rdfs:label "Rota Miscellanea (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "Rota Misc."@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Sacra Romana Rota, Miscellanea"^^xsd:string ;
    skos:definition """Rota Miscellanea bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist.

 Diese Serie umfasst eine Sammlung von Privilegien und Sonderrechten, welche die Päpste den Richtern der Römischen Rota (den Rota-Auditoren) im Laufe der Zeit gewährt haben. (RG X S. LX)"""@de .

:Rotanotar a owl:Class ;
    rdfs:label "Rotanotar"@de ;
    rdfs:subClassOf :Kuriennotar ;
    skos:definition "Ein Rotanotar ist ein Notar der päpstlichen Kurie, der einem der zwölf Rotaauditoren zugeordnet war; jeweils vier Rotanotare taten Dienst bei einem Rotaauditor. Vgl. Thomas Frenz, „Notarius“, in: LexMA 6, Sp. 1275–1276."@de .

:Rueckerstattung_von_bereits_geleisteten_Zahlungen a owl:Class ;
    rdfs:label "Rückerstattung von bereits geleisteten Zahlungen"@de ;
    :stringInRGX "recip. 20 fl. adc. quos dudum solvit"@la ;
    rdfs:subClassOf :Kammer_zahlt_Geld_an_Person ;
    skos:definition "Rückerstattung bereits geleisteter Zahlungen bezeichnet einen Zahlungsanlass, bei dem die Kurie einer Person zuvor entrichtete Geldbeträge (z. B. Annaten) ganz oder teilweise zurückzahlt, typischerweise dann, wenn der mit der Zahlung verbundene Rechts- oder Erwerbsvorgang nicht zustande gekommen ist."@la ;
    skos:editorialNote """bezieht sich auf das Verb recip., gemeint ist, Person empfängt eine Zahlung von der Kurie

wird durch die Kurie an eine Person ausgezahlt

Vgl. RG Bearbeitungshinweise, S. 74-75 (zum Fondo Camerale).

In den Bearbeitungshinweisen: "Rückzahlung", gemeint sind Rückerstattungen, z.B. von geleisteten Annatenzahlungen"""@de ;
    skos:example "Ludovicus de Viridivalle cler. Leod.: recip. 20 fl. adc. quos dudum solvit pro annat. perp. capn. ad alt. s. Catherine in eccl. s. Petri Beken. Leod. dioc. quam n. assequi potuit 15.apr.75 FC I 846 158r"@la .

:Rueckzahlung_von_zu_unrecht_erhaltenen_Pfruendeneinkuenften a owl:Class ;
    rdfs:label "Rückzahlung von zu unrecht erhaltenen Pfründeneinkünften"@de ;
    :stringInRG "fruct. male"@la ;
    rdfs:subClassOf :Person_zahlt_Geld_an_Kammer ;
    skos:definition "Rückzahlung von zu unrecht erhaltenen Pfründeneinkünften bezeichnet einen Zahlungsanlass, bei dem eine Person der Kurie Einkünfte aus einer kirchlichen Pfründe zurückerstattet, die sie ohne rechtmäßigen Anspruch oder entgegen den geltenden Bestimmungen erhalten hat."@de ;
    skos:example "Albertus Hesse (de Steynfurd) presb. Wormat. solv. fruct. male percept. ex vicar. Spiren. 6 febr. 1426 Q 3 223r. (RG IV 00168)"@la .

:Saekularkanoniker a owl:Class ;
    rdfs:label "Säkularkanoniker"@de,
        "canonicus secularis"@la ;
    :stringInRG "can. sec."@la ;
    rdfs:subClassOf :Kanoniker ;
    skos:definition "Ein Säkularkanoniker ist ein Kleriker, der als Mitglied eines Dom- oder Kollegiatstifts ohne Ordensgelübde in der Welt lebt und am gemeinschaftlichen Gottesdienst sowie an den Aufgaben des Kapitels beteiligt ist."@de ;
    skos:example "RG IV 04938: Henricus de Puteo can. sec. eccl. Assinden. Colon. dioc.: de par. eccl. in Louerich Colon. dioc. vac. p. invalidam perm. inter Wilhelmum de Cronenborch d. Camen et Arnoldum Korff 14 iun. 1420 S 144 170v."@la .

:Schilling a owl:Class ;
    rdfs:label "Schilling"@de,
        "solidus"@la ;
    :stringInRG "sol."@la ;
    rdfs:subClassOf :Waehrung ;
    skos:definition "Ein Schilling ist eine im RG vorkommende Währungseinheit, die seit dem 8. Jahrhundert als Rechnungseinheit für ein Vielfaches des Pfennigs bzw. Denars verwendet wurde. Im 14. und 15. Jahrhundert trat neben den Schilling als Rechnungseinheit der tatsächlich geprägte Schilling. Vgl. P. Berghaus, „Schilling“, in: LexMA 7, Sp. 1465."@de ;
    skos:editorialNote "Achtung: Die Bezeichnung sol. kann abhängig vom Kontext für eine Währung (solidus = Schilling) oder für solutus bzw. soluta (gelöst, gezahlt, ledig) stehen."@de ;
    skos:example "RG IX 00226: Andreas Piperii solvit collegio card. 422 fl. adc. 11 sol. 1 den. p. manus Guglielmi et Johannis de Pacciis 3. ian. 69 OS 80 205r, 4. ian. 1469 OS 79 166r."@la .

:Schluesselwaechter a owl:Class ;
    rdfs:label "Schlüsselwächter"@de ;
    :stringInRGX "custos conclavis"@la ;
    rdfs:subClassOf :Waechter ;
    skos:definition "Ein Schlüsselwächter (custos conclavis) ist eine Person, die für die Verwahrung der Schlüssel und die Kontrolle des Zugangs zu bestimmten abgeschlossenen Räumen zuständig ist."@de ;
    skos:example "RG IV 03988: Haubt Marscalcus de Pappenheym Sigismundi regis ac imperii generalis marscalcus ac custos conclavis de mort. artic.; alt. port.; interd.; ante diem; confess.; mort. artic. pro Clara Marscalkin moniali mon. in Zimeren o. Cist. August. dioc.; indulg. pro par. eccl. s. Galli in Pappenheim Eistet. dioc. 25 nov. 1417 S 106 298."@la .

:Scholar a owl:Class ;
    rdfs:label "Scholar"@de ;
    :stringInRG "scol."@la ;
    :stringInRGX "scolaris"@la ;
    rdfs:subClassOf :Personenzuschreibung ;
    skos:definition "Ein Scholar ist im mittelalterlichen Universitätskontext ein Angehöriger der Schulen oder Universitäten; meist bezeichnet der Begriff einen Schüler oder Studenten, insbesondere einen Lernenden ohne akademischen Grad im Gegensatz zu Bakkalaren, Lizentiaten und Lehrenden. Vgl. J. Verger, „Scholares“, in: LexMA 7, Sp. 1519–1520."@de ;
    skos:example "RG 5/33: Adolffus de Nassauw scol. Trever. de disp. sup. def. nat. ( com. s., c. ) 15. mai. 1434 S 301 235vs."@la .

:Scholaster a owl:Class ;
    rdfs:label "Scholaster"@de,
        "scholasticus"@la ;
    :stringInRG "scol."@la,
        "scolast."@la,
        "scolastr."@la ;
    rdfs:subClassOf :Stiftsamt_Leitung ;
    skos:definition "Ein Scholaster ist ein Kleriker, meist ein Kanoniker, der an einem Kathedral- oder Stiftskapitel für den Schulbetrieb verantwortlich war. Zu seinen Aufgaben gehörten die Leitung der Dom- oder Stiftsschule, die wissenschaftliche Ausbildung angehender Domherren und teils junger Adliger, die Erteilung der licentia docendi, die Ernennung und Kontrolle von Magistern sowie die Jurisdiktion über Schüler. Vgl. Wentz/Schwineköper 1,1, S. 143; J. Verger, „Scholasticus“, in: LexMA 7, Sp. 1520–1521."@de ;
    skos:editorialNote "Die Abkürzung scol. ist kontextabhängig zu prüfen, da sie nur selten für Scholaster steht und meist Scholare oder Schüler bezeichnet."@de ;
    skos:example "RG II 00361: Albertus Jastrabetz scolast. Gneznen. alt. port. 31 iul. 1394 L 34 217v."@la,
        "RG IV 00213:  Albertus Ozen (Osen) cler. Paderburn. de scolastr. eccl. s. Stephani Magunt. vac. p. res. Johannis de Selheym qui collect. fuit 13 mart. 1422 S 161 262v."@la .

:Schultheiss a owl:Class ;
    rdfs:label "Schultheiß"@de ;
    :stringInRGX "scultetus"@la ;
    rdfs:subClassOf :Kommunale_Aemter ;
    skos:definition "Ein Schultheiß ist ein weltlicher Amtsträger, der insbesondere im dörflichen Bereich richterliche Befugnisse und Funktionen der Dorfobrigkeit ausüben konnte. Er konnte je nach Ort durch die Gemeinde gewählt oder durch den Dorfherrn eingesetzt werden; sachlich verwandte Bezeichnungen sind unter anderem Meier, Vogt und Ammann. In vielen spätmittelalterlichen Städten fungierte der Schultheiß als Richter mit beigeordneten Schöffen. Vgl. Ebel, „Schultheiß“, in: LexMA 7, Sp. 1591–1592."@de ;
    skos:example "Jacobus de Paltzow scultetus ville de Paltzow laic. et Catharina ux. Pomezan. dioc. rem. plen. 3. dec. 1450 L 462 242r."@la .

:Schutzbrief a owl:Class ;
    rdfs:label "Schutzbrief"@de ;
    :stringInRG "de conserv."@la,
        "m. conserv."@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Ein Schutzbrief ist eine päpstliche littera conservatoria, durch die Kirchen, Klöster, Kapitel, einzelne kirchliche Personen oder ihre Güter unter Schutz gestellt werden und Konservatoren mit gerichtlichen Vollmachten bestellt werden, um Gegner des zu Schützenden vorzuladen und ihm Recht zu verschaffen. Vgl. RG 2, S. 39. Im RG erscheint die littera conservatoria bonorum als allgemeiner Schutzbrief für Kirchen und Klöster im Regest meist als de conserv. Vgl. Bearbeitungshinweise, S. 64."@de ;
    skos:example "RG II 00266: Adilheydis de Lossow abba etc. mon. e. m. Gubin o. Cist. Misnen. dioc. m. conserv. privil. 13 dec. 1400 L 85 255v."@la,
        "RG IV 00530: Anselmus olim ep. August.: de conserv. ne iudicio laicali in op. Ulme respondere cogatur […]"@la,
        "[…] de n. evocando et de conserv. presertim contra iudices in Vestphalia et Colon. dioc. c. derog. constit. Bonifacii VIII. et concil. gener. de 2 dietis […]"@la .

:Schwur a owl:Class ;
    rdfs:label "Schwur"@de ;
    :stringInRG "iuram."@la ;
    :stringInRGX "iuramentum"@la,
        "iurare"@la,
        "periurium"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Ein Eid / Schwur ist eine rituell gebundene Erklärung, durch die die Wahrheit einer Aussage über Vergangenes oder Gegenwärtiges oder die Verbindlichkeit eines Versprechens für die Zukunft unter Anrufung Gottes bekräftigt wird."@de ;
    skos:example "RG III 00833: […] absol. a quasi falso iuramento […]"@la,
        "RG III 01277: […] absol. de reatu periurii […]"@la,
        "RG III 01780: […] absol. a iuram. de non alibi ac in studio Paduan. insignia doctoratus recip. […]"@la,
        "RG III 01837: […] absol. de periurio in proc. […]"@la,
        "RG IV 02001:[…] de absol. quia non fecit residentiam in vicar. ad alt. s. Andree in eccl. b. Marie ad Gradus Magunt. sicut iuravit […]"@la .

:Secretaria_Camerae_I a owl:Class ;
    rdfs:label "Secretaria Camerae (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IX"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "Sec. Cam."@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Camera Apostolica, Secretacia Camerae"^^xsd:string ;
    skos:definition """Secretaria Camerae bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Serie umfasst Abrechnungen über die Einnahmen aus dem Ablasswesen. (RG X S. LXX)"""@de .

:Seelsorge a owl:Class ;
    rdfs:label "Seelsorge"@de ;
    :stringInRG "c. c."@la,
        "c. cura"@la,
        "c.c."@la,
        "cum cura"@la ;
    rdfs:subClassOf :Pfruendenpflicht ;
    skos:definition "Seelsorge ist die persönliche Zuwendung an Einzelne oder Gruppen zur Beratung und Ermahnung in Fragen des Glaubens und der christlichen Lebensgestaltung. Vgl. D. Kurze, „Seelsorge, I. Westkirche“, in: LexMA 7, Sp. 1681–1682."@de ;
    skos:example "RG VI 00323: Arnoldus Petri de Leydis cler. Traiect. dioc. fam. pape bac. in decr. litt. ap. abbrev.: exten. gr. expect. de can. sub expect. preb. eccl. b. Marie Traiect. necnon benef. s. c. ad coll. abb. etc. mon. s. Adalberti Egmonden . o. s. Ben. Traiect. dioc. ad benef. c. c. 14. iun. 1447 L 443 36vs."@la .

:Segenerhalt a owl:Class ;
    rdfs:label "Segenerhalt"@de ;
    :stringInRG "munus bened."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Segenerhalt bezeichnet einen thematischen Bezugspunkt, auf den sich eine Lizenz bezieht, wenn einer Person gestattet wird, einen kirchlichen Segen von einem dazu befugten Amtsträger zu empfangen."@de ;
    skos:example "RG I 00128: […] lic. recipiendi munus bened. a quocunque antistite […]"@la .

:Sekretaer a owl:Class ;
    rdfs:label "Sekretär"@de ;
    :stringInRG "secr."@la ;
    :stringInRGX "secretarius"@la ;
    rdfs:subClassOf :Herrschaftsnahe_Verwaltungs-_und_Hofaemter ;
    skos:definition "Ein Sekretär (secretarius) ist ein herrschaftsnaher Berater oder Kanzleiamtsträger, der seit dem Spätmittelalter im Umfeld der deutschen Könige und in der Herrscherkanzlei begegnet. Sekretäre verfügten häufig über besondere Qualifikationen wie juristische Bildung oder stilistische Fähigkeiten, standen über einfachen Schreibern und konnten mit politischen Missionen betraut werden; am Ende des Mittelalters wurde Sekretär zu einer festen Rangbezeichnung innerhalb der Kanzlei zwischen Schreib- und Registraturpersonal und Räten. Zu ihren Aufgaben gehörten nach der Kanzleiordnung von 1494 die Ausfertigung von Konzepten sowie die Überwachung von Reinschrift und Registrierung. Vgl. Csendes, „Sekretär, I. Deutsches Reich“, in: LexMA 7, Sp. 1722–1723."@de ;
    skos:editorialNote "Die Bezeichnungen secr. und secretarius sind kontextabhängig aufzulösen: Sie können den Kuriensekretär, etwa secr. pape, oder andere Sekretäre bezeichnen, etwa Sekretäre von Königen oder Bischöfen (secr. regis o. Ä.). Vgl. Kuriales Amt."@de ;
    skos:example "RG I 01230: Henricus de Ludenschede (Ludenstede) cler. Colon. dioc. secretarius regis Francorum de benef. ad coll. ep. etc. Leod. vel de can. sub expect. preb. eccl. s. Cassii Bunnen. Colon. dioc. S 67 127."@de,
        "RG V 00245: Andreas Derslai de Jaczkowe Andreas Derslai de Jaczkowe cler. Gneznen. dioc., ex utr. de nob. gen., secr. Alberti [Jastrzembiec] aep. Gneznen. (Branda [de Castillione] ep. Portuen. card. Placentin. supplic. ) de can. et preb. eccl. Cracov. (15 m. arg. ) vac. p.o. Nicolai de Lubanija fam. d. card.; n.o. can. et preb. ac alt. b. Marie et s. Stanislai in eccl. Gneznen. et par. eccl. in Jantzewo Gneznen. dioc. (insimul 24 m. arg. ) 26. ian. 1432 S 274 144r."@la .

:Senior a owl:Class ;
    rdfs:label "Senior"@de ;
    :stringInRGX "senior"@la ;
    rdfs:subClassOf :Kanoniker ;
    skos:definition "in Senior ist der dienstälteste Kanoniker eines Stiftskapitels, der innerhalb der Gemeinschaft eine ehrenvolle Vorrangstellung einnimmt, ohne formelle Leitungsbefugnis auszuüben. Die Stellung ist nicht mit einem zusätzlichen Einkommen verbunden und daher als Ehrenamt zu verstehen."@de .

:Serviten a owl:Class ;
    rdfs:label "Serviten"@de ;
    :stringInRG "fr. servorum b. Marie o. s. Aug."@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Serviten sind ein religiöser Orden. \"Die Serviten entstanden in der 1. Hälfte des 13. Jahrhunderts als ein klerikaler, den Mendikanten zugeordneter Orden in der Nähe von Florenz. Sie lebten nach der Augustinusregel und wurden 1304 durch Benedikt XI. bestätigt. Im 14. Jahrhundert breitete sich der Orden auch in Deutschland aus, im 15. Jahrhundert folgten Klostergründungen in Frankreich, Spanien und Portugal. In der Reformationszeit wurden alle deutschen Konvente aufgelöst. Zu Beginn des 17. Jahrhunderts erfolgte durch Erzherzogin Anna Katharina Gonzaga die Wiedereinführung des Ordens im deutschsprachigen Raum.\" (https://database.factgrid.de/wiki/Item:Q640763)"@de .

:Servitia_Minuta_I a owl:Class ;
    rdfs:label "Servitia Minuta (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string ;
    :stringInRG "SM"@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Servitia Minuta"@la ;
    skos:definition """Servitia Minuta bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist.

In dieser Serie wurden Gebühren und Einkünfte von verschiedenen Ämtern an der Kurie dokumentiert. (RG V S. CXVI)"""@de .

:Servitienobligationen_I a owl:Class ;
    rdfs:label "Servitienobligationen (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG II"^^xsd:string ;
    :stringInRG "OS"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Arch. Vat. Fondo dell’ Arech. di Stato 1830, 1408—1417"^^xsd:string ;
    skos:definition """Servitienobligationen bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Serie umfasst förmliche Zahlungsverpflichtungen, genauer gesagt Servitienobligationen aus dem Pontifikat Gregors XII. (RG II S. 22)"""@de .

:Sezione_Magliabechiana_I a owl:Class ;
    rdfs:label "Sezione Magliabechiana (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG V"^^xsd:string ;
    :stringInRG "Florenz"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Florenz ;
    skos:altLabel "Firenze, Biblioteca Nazionale Centrale, Sezione Magliabechiana, Classe XXXI, Codice 63"^^xsd:string ;
    skos:definition """Sezione Magliabechiana bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Sie umfasst zeitgenössische Niederschriften über die Übergabe von litterae provisionis an den päpstlichen Vizekämmerer, der jeweils durch seine Unterschrift („Ita est“ + Name) den Empfang bestätigte. Die Laufzeit des Bestandes erstreckt sich von 1431 bis 1433. (RG V S. LV)"""@de .

:Siegelamt a owl:Class ;
    rdfs:label "Siegelamt"@de ;
    :stringInRGX "bullaria"@la ;
    rdfs:subClassOf :Kuriale_Institution ;
    skos:altLabel "Bullarie"@de ;
    skos:definition "Das Siegelamt ist eine kuriale Institution, der die Besiegelung päpstlicher Urkunden oblag. Funktional gehörte es als Bullarie zur Kanzlei, war wegen der Siegel- bzw. Taxgelder jedoch organisatorisch der Apostolischen Kammer unterstellt. Vgl. RG 3, S. 25*."@de ;
    skos:example "RG VII 00385: Conradus Ingenwin(c)kel de Capella cler. Colon. ( dioc. ) fam. ap. surrog. Johanni de Macaronibus cler. Penestrin. ad off. lectorie litt. ap. in bullaria ap. vac. p. o. Johannis Barne 3 mai. 1457 V 465 306rss."@la .

:Simonie a owl:Class ;
    rdfs:label "Simonie"@de ;
    :stringInRG "simonia"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Simonie bezeichnet den unerlaubten Kauf oder Verkauf geistlicher Ämter, Sakramente oder kirchlicher Gnaden gegen Geld oder andere Gegenleistungen."@de ;
    skos:example "RG IV 00782: […] de absol. quod B. Alphardo pro perm. can. et preb. […] pecuniam concesserat […]"@la,
        "RG IX 00002: […] de absol. a labe simonie […]"@la .

:Sinekure a owl:Class ;
    rdfs:label "Sinekure"@de ;
    :stringInRG "s. c."@la,
        "s.c."@la,
        "sine cura"@la ;
    rdfs:subClassOf :Pfruendenpflicht ;
    skos:definition "Eine Sinekure bezeichnet eine kirchliche Pfründe ohne Seelsorgeverpflichtung."@de ;
    skos:example "RG VIII 00010: Adam Hofmaister de Froydenperg cler. Ratisbon. dioc. de perp. s. c. benef. sive capel. s. Oswaldi in civit. Ratisbon. (4 m. arg. ) vac. p. o. Stephani Buchmer 2. oct. 1463 S 556 159v."@la .

:Skriptor a owl:Class ;
    rdfs:label "Skriptor"@de ;
    :stringInRGX "scriptor"@la ;
    rdfs:subClassOf :Herrschaftsnahe_Verwaltungs-_und_Hofaemter ;
    skos:definition "Ein Skriptor ist ein Schreiber in einer weltlichen Kanzlei, der an der Ausfertigung oder Abschrift von Urkunden und anderem Kanzleischriftgut beteiligt ist."@de ;
    skos:editorialNote "Die Bezeichnungen script. und scriptor sind kontextabhängig aufzulösen: Sie können sowohl einen Kurienskriptor als auch einen weltlichen Skriptor bezeichnen."@de ;
    skos:example "RG IV 04752:Henricus ( d. ) de Maguntia cler. Herbip. script. fam. Sigismundi regis in cancellaria Sigismundi regis scriptor: de conf. par. eccl. in Echzel Magunt. dioc. sup. qua litig. Johannes Deynen de Wildungen, n. o. [.], alt. s. Agnetis in hosp. s. Spiritus Frankenforden. d. dioc., vicar. eccl. ss. Marie et Georgii 7 dec. 1417 S 113 15."@la .

:Solutionsregister_I a owl:Class ;
    rdfs:label "Solutionsregister (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG I"^^xsd:string,
        "RG II"^^xsd:string,
        "RG III"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "O"^^xsd:string,
        "OS"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Arch. Vatic. Oblig. et Solut."^^xsd:string,
        "Obligationes et Solutiones"^^xsd:string,
        "Archivio Segreto Vaticano, Obligationes et Solutiones"@la ;
    skos:definition """Solutionsregister bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Serie beinhaltet Provisionsregister, welche Verpflichtungen zur Zahlung von vornehmlich Servitien dokumentieren, sowie die dazugehörigen Quittungen über getätigte Zahlungen. (Fink 1943 S. 44 f.)"""@de ;
    skos:editorialNote """O (RG I, II, III, IV);
OS (RG V, VI, VII, VIII, IX, X)"""^^xsd:string .

:Spese_Minute_I a owl:Class ;
    rdfs:label "Spese Minute (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG V"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string ;
    :stringInRG "SpM"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale I, Spese Minute (di Palazzo o del cubiculario)"^^xsd:string ;
    skos:definition """Spese Minute bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Serie beinhaltet unter anderen Abrechnungen über die laufenden Ausgaben des päpstlichen Haushalts aus dem Zeitraum von 1472 bis 1478. (RG VIII S. LV f.)"""@de .

:Spese_del_Maggiordomo_I a owl:Class ;
    rdfs:label "Spese del Maggiordomo (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VIII"^^xsd:string ;
    :stringInRG "SpMag"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale I: Spese del Maggiordomo"^^xsd:string ;
    skos:definition """Spese del Maggiordomo bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Vergleichbar mit den Spese Minute umfasst diese Serie Rechnungen des päpstlichen Haushalts aus dem Zeitraum von August 1459 bis März 1460. (RG VIII S. LVII)"""@de .

:Spitalkapelle a owl:Class ;
    rdfs:label "Spitalkapelle"@de ;
    :stringInRGX "capella hosp. Alcmarien. Traiect. dioc."@la ;
    rdfs:subClassOf :Kapelle ;
    skos:definition "Eine Kapelle, die sich in einem Spital befindet."@de ;
    skos:example "RG IV 00055: Adrianus Ludolphi cler. Traiect. prov. de vicar. ad alt. b. Marie in capella hosp. Alcmarien. Traiect. dioc. vac. p. o. Johannis de Petten in curia 6 aug. 1422 L 223 283v."@de .

:Statusfeststellung a owl:Class ;
    rdfs:label "Statusfeststellung"@de ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Statusfeststellung bezeichnet einen deklaratorischen Akt, durch den das Bestehen eines bestimmten persönlichen Status oder einer sozialen bzw. institutionellen Rolle einer Person durch den Papst festgestellt wird."@de ;
    skos:example "RG V 02749: […] de decl. quod ipse H. ante et post assumptionem Eugenii IV. fam. pape fuit […]"@la .

:Statut_Apostolisch a owl:Class ;
    rdfs:label "Statut Apostolisch"@de ;
    :stringInRGX "statuto ap."@la ;
    rdfs:subClassOf :Statut ;
    skos:definition "Statut_Apostolisch bezeichnet im RG den Bezug auf meist nicht weiter ausgeführte apostolische Statuten."@de ;
    skos:example "RG VI 02759: Johannes Kuchenmeister cler. Magunt. dioc. de valore perinde gr. expect. ac reserv. n. o. statuto ap. sup. pluralitate benef. 13. mart. 1451 S 449 165vs, L 461 180rss."@la .

:Statut_Dioezese a owl:Class ;
    rdfs:label "Statut Diözese"@de ;
    :stringInRGX "statutis d. Gneznen. dioc."@la ;
    rdfs:subClassOf :Statut ;
    skos:definition "Statut_Diözese bezeichnet im RG den Bezug auf meist nicht weiter ausgeführte diözesane Statuten."@de ;
    skos:example "RG V 06172: […] n.o. <statutis d. Gneznen. dioc. et quod iuram. in absentia prestet>, prov. de can. et preb. […]"@la .

:Statut_Kardinal a owl:Class ;
    rdfs:label "Statut Kardinal"@de ;
    :stringInRGX "statutis card. s. Clementis"@la ;
    rdfs:subClassOf :Statut ;
    skos:definition "Statut Kardinal bezeichnet im RG den Bezug auf meist nicht weiter ausgeführte Statuten, die von Kardinälen ausgingen."@de ;
    skos:example "RG II 00681: […] n. o. statutis editis p. card. Brandam […]"@la,
        "RG IV 04754: […] n. o. statutis card. s. Clementis […]"@la .

:Statut_Kloster a owl:Class ;
    rdfs:label "Statut Kloster"@de ;
    :stringInRGX "statutis fundationis per Catherinam et Lucardam sorores d. Stockern datis"@la ;
    rdfs:subClassOf :Statut ;
    skos:definition "Statut Kloster bezeichnet im RG den Bezug auf meist nicht weiter ausgeführte klösterliche Statuten."@de ;
    skos:example "RG III 00454: Conradus Bart rect. alt. s. Barbare in mon. s. Catherine Nouiopidi Francford. Magunt. dioc. […] n. o. statutis fundationis per Catherinam et Lucardam sorores d. Stockern datis […]"@la,
        "RG VIII 05710: […] c. derog. statutis o. Cist. […]"@la .

:Statut_Konzil a owl:Class ;
    rdfs:label "Statut Konzil"@de ;
    :stringInRGX "statutis et decretis concil. Basil."@la ;
    rdfs:subClassOf :Statut ;
    skos:definition "Statut Konzil bezeichnet im RG den Bezug auf meist nicht weiter ausgeführte konziliare Statuten."@de ;
    skos:example "RG V 00302: Andreas Petri (I) cler. Leod. dioc. de prepos. eccl. ss. Justi et Clementis Bebracen. Magunt. dioc. (10 m. arg., p. can. prebend. et emancipatum d. eccl. regi solita) vac. p. resign. Johannis [Rodolphi de] Clivis; n.o. statutis et decretis concil. Basil. 7. ian. 1436 S 318 14rs."@la .

:Statut_Spital a owl:Class ;
    rdfs:label "Statut Spital"@de ;
    :stringInRGX "statutis d. hosp."@la ;
    rdfs:subClassOf :Statut ;
    skos:definition "Statut Spital bezeichnet im RG den Bezug auf meist nicht weiter ausgeführte Statuten eines Spitals."@de ;
    skos:example "RG VIII 05160: […] c. derog. statutis d. hosp. […]"@la .

:Statut_Stift a owl:Class ;
    rdfs:label "Statut Stift"@de ;
    :stringInRGX "statutis in fund. d. prepos."@la ;
    rdfs:subClassOf :Statut ;
    skos:definition "Statut Stift bezeichnet im RG den Bezug auf meist nicht weiter ausgeführte Statuten eines Stifts."@de ;
    skos:example "RG IV 12827: Poznan capit.: ref. sup. statutis […]"@la,
        "RG IX 05803: […] prep. eccl. s. Pancratii Leyden. Traiect. dioc., can. eccl. Traiect.: de disp. ut unac. d. prepos. dignitatem in eccl. Traiect. recip. valeat, n.o. statutis in fund. d. prepos. […]"@la .

:Stiftskapitel a owl:Class ;
    rdfs:label "Stiftskapitel"@de ;
    :stringInRG "dec. etc. eccl."@la,
        "prep. etc. eccl."@la ;
    rdfs:subClassOf :Personengruppe ;
    skos:definition "Ein Stiftskapitel ist die leitende Gemeinschaft von Geistlichen an einem kirchlichen Stift."@de ;
    skos:example "RG IV 00127: Albertus Kukelem cler. Monast. fam. Johannis ep. Theanen. benef. ad coll. prep. etc. eccl. s. Mauritii e. m. Monast. 29 ian. 1418 V 357 217r."@la .

:Stiftskirche a owl:Class ;
    rdfs:label "Stiftskirche"@de ;
    :stringInRGX "eccl. colleg. s. Clementis in Wisschel"@la ;
    rdfs:subClassOf :Kirche ;
    skos:definition "Eine Stiftskirche ist die Hauptkirche eines kirchlichen Stifts, in der das Stiftskapitel regelmäßig Gottesdienst feiert und seine liturgischen Aufgaben wahrnimmt."@de ;
    skos:example "RG IV 00040: […] de transl. eccl. colleg. s. Clementis in Wisschel ad op. Calcar et colleg. eccl. s. Martini in Seeflit ad op. Crauenborch et de unione c. par. eccl. dd. op. et erectione in eccl. colleg. […]"@la,
        "RG V 01758: Ernestus Aurifaber Ernestus Aurifaber can. eccl. Magdeburg., <thesaur. eccl. Hildesem.>, licent. in decr., qui R. cur. p. 16 an. secutus est: de disp. ut prepos. eccl. b. Marie Halberstad. unac. thesaur. eccl. Hildesem. et alio benef. incompat. retin. val. ad vitam 16. apr. 38 S 347 175rs, 5. mai. 38 S 349 49rs, 27. mai. 38 S 348 273vs, de ref. 16. iul. 1438 S 349 295v."@la .

:Stiftsvikar a owl:Class ;
    rdfs:label "Stiftsvikar"@de ;
    :stringInRGX "vicarius"@la ;
    rdfs:subClassOf :Stiftsamt_Amt ;
    skos:definition "Ein Stiftsvikar ist ein Vikar, der als Vertreter des Bischofs in einem Stift mit ordentlicher oder besonders übertragener Amtsgewalt tätig war. Vgl. M.-L. Heckmann, „Vikar, -iat“, in: LexMA 8, Sp. 1663–1664."@de .

:Stiftung a owl:Class ;
    rdfs:label "Stiftung"@de ;
    :stringInRGX "dote"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"Das Substantiv »S.«, das mit lat. fundatio, frz. fondacion, zusammengestellt werden kann, ist erst seit dem 14. Jh. belegt; das Verb »stiften« gebrauchte hingegen schon →Notker Labeo um die Jahrtausendwende, und zwar im Sinne von Gründungen, die dauernden Bestand haben […] S.en wurden demnach dadurch errichtet, daß der Initiator ein größeres Vermögen zur Verfügung stellte - meist Landbesitz oder sonstige Immobilien -, das auf Dauer für sich bestehen, also nie in den Besitz eines Dritten übergehen sollte. Die Erträge oder Zinsen des Besitztums sollten bestimmten Personen und Personengruppen zufallen, die für ihre wirtschaftl. Förderung zum Stiftergedenken verpflichtet waren. Meist sind dies Kleriker oder Mönche gewesen, dazu kamen die Armen, die Kranken und Bedürftigen in Spitälern, die Künstler v. a. im Bereich des Sakralen oder die Studenten der ma. Univ.en. Stiftermemoria bestand aber nicht allein darin, daß die materiell Geförderten ihres Wohltäters im Gebet oder beim Mahl gedachten; vielmehr hatte der Stifter vorgesehen, daß die von ihm bestellten Exekutoren und Verwalter der S. in seinem Namen handelten, indem sie Arme versorgten, Schüler beherbergten usw. […]\" (M. Borgolte, \"Stiftung, I. Abendländischer Westen\", in: LexMA 8, Sp. 178-180)"@de ;
    skos:example "RG IV 01444: Cristianus Cobant (Coband, Comband) o. Prem. et capit.: de conf. ordinationis quond. Winrici ep. Osil. sup. bonis relictis pro dote beneficii et piis usibus solvendis 30 dec. 1426 S 205 187v, L 269 294v."@la .

:Student a owl:Class ;
    rdfs:label "Student"@de ;
    :stringInRGX "in iure can. studens"@la,
        "scol. de univ. studii Prag."@la ;
    rdfs:subClassOf :Personenzuschreibung ;
    skos:definition "Ein Student ist eine Person, die in einem Regest als an einer Universität studierend oder ehemals studierend bezeichnet wird, unabhängig davon, ob ein erworbener akademischer Grad genannt ist."@de ;
    skos:editorialNote "scol. kann auch einen Schüler im außeruniversitären Kontext bezeichnen; diese Bedeutung ist hier nicht gemeint."@de ;
    skos:example "Albertus Milinchus cler. Colon. in alma Urbe in iure can. studens: ref. disp. sup. incompat. 5 mart. 1428 S 222 203v."@la,
        "Alexius de Strozis o. pred., qui in Bononien. ac in nonnullis aliis Anglie ceterorumque locorum studiis alias licet cursorie pro forma dicti gradus assequenda suum studium perfecit, nuper per Thomam mag. gen. o. pred. . . ad legendum libros sent. in studio Erforden. Magunt. dioc. pro cursu et forma magisterii in s. theol. consequendis deputatus lic. in univ. studii Florentin. prefatum cursum incipiendi 27 nov. 1409 L 137 101."@la,
        "RG 3/307: Augustinus de Nisa laicus Wratislav. dioc. olim scol. de univ. studii Prag. […]"@la .

:Studienganggruendung a owl:Class ;
    rdfs:label "Studienganggründung"@de ;
    :stringInRGX "fundandi studium generale"@la ;
    rdfs:subClassOf :Gruendung ;
    skos:definition "Studienganggründung bezeichnet den durch eine kirchliche und/oder weltliche Autorität genehmigten Vorgang der Einrichtung eines organisierten Studienbetriebs."@de ;
    skos:example "RG IV 02770: Ericus rex Dacie etc. (et Pomeranie dux) de lic. fundandi studium generale 26 ian. 1419 S 120 254."@la .

:Studium a owl:Class ;
    rdfs:label "Studium"@de ;
    :stringInRGX "studendi"@la,
        "studium"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Studium bezeichnet einen organisierten Lehr- und Lernbetrieb im universitären Kontext, in dem an einer Universität ein bestimmtes Fachgebiet systematisch gelehrt und erlernt wird."@de ;
    skos:example "RG 4/241: […] de lic. studendi leg. civiles […]"@la,
        "RG IX 01340: […] licentia ad studium gener. usque ad 7 an. studere […]"@la .

:Stundengebet a owl:Class ;
    rdfs:label "Stundengebet"@de ;
    :stringInRGX "horas canonicas dicere"@la,
        "horas dicere"@la ;
    rdfs:subClassOf :Gottesdienst ;
    skos:altLabel "Brevier"@de ;
    skos:definition "\"Erlaubnis, das Beten des Breviers (der kanonischen Stunden) in der an der Kurie praktizierten verkürzten Form vorzunehmen.\" (Bearbeitungshinweise, S. 62)"@de ;
    skos:example "RG IV 00861: […] lic. dicendi horas more Romano […]"@la,
        "RG IV 04039: […] de conc. quod horas canonicas dicere debent ad usum aliorum mon. o. s. Ben. propria consuetudine in melius reducta […]"@la .

:Subdiakon a :Hoehere_Weihegrade,
        owl:NamedIndividual ;
    rdfs:label "Subdiakon"@de ;
    :stringInRG "subdiac."@la ;
    skos:definition "Ein Subdiakon ist ein Kleriker mit Subdiakonatsweihe, deren Amt sich vermutlich aus dem älteren Akolythat entwickelte und als Vorbereitungsstufe für Diakonat oder Presbyterat diente. Seit dem 12. Jahrhundert wurde der Subdiakonat wegen der mit ihm verbundenen Zölibatsverpflichtung zu den ordines sacri gerechnet; im Mittelalter wurde er liturgisch durch die Überreichung von Epistolar, Amikt, Manipel und Tunicella an den Diakonat angeglichen. Vgl. Kleinheyer, „Subdiakonat, Subdiakon“, in: LThK 9, Sp. 1133; Puza, „Weihe, -grade, -hindernisse“, in: LexMA 8, Sp. 2106."@de ;
    skos:editorialNote "Kombinationen aus Kleriker- oder Weihegradangabe und Diözese, z. B. cler. Colon. dioc., acol. Colon. dioc., subdiac. Colon. dioc., diac. Colon. dioc. oder presb. Colon. dioc., bezeichnen im RG-Kontext die Inkardination, also die Diözese, in der der Kleriker den genannten Grad empfangen hat; sie bezeichnen nicht notwendig seinen aktuellen Aufenthalts-, Amts- oder Wirkungsort."@de .

:Subkollektor a owl:Class ;
    rdfs:label "Subkollektor"@de ;
    :stringInRG "subcollect."@la,
        "succoll."@la ;
    :stringInRGX "subcollector"@la,
        "succollector"@la ;
    rdfs:subClassOf :Funktion ;
    skos:definition "Ein Subkollektor ist ein von einem päpstlichen Kollektor bestellter nachgeordneter Beauftragter, der beim Einzug kurialer Zahlungen mitwirkt und nicht unmittelbar der apostolischen Kammer, sondern dem bestellenden Kollektor verantwortlich ist. Vgl. Frenz, Papstdiplomatik, „collector“; RG 3, S. 31*."@de ;
    skos:example "RG IV 00235: Albertus Sapientis dec. eccl. s. Petri iun. Argent. fit succoll. in civitate et dioc. Argent. 27 ian. 1418 V 348 33v."@la .

:Suffraganbischof a owl:Class ;
    rdfs:label "Suffraganbischof"@de ;
    :stringInRG "suffrag."@la ;
    :stringInRGX "suffraganeus"@la ;
    rdfs:subClassOf :Bischof ;
    skos:definition "Ein Suffraganbischof ist ein Bischof, der als Diözesanbischof einer Kirchenprovinz dem Metropoliten bzw. Erzbischof untersteht; der Begriff kann außerdem einen Hilfs- oder Weihbischof bezeichnen."@de ;
    skos:example "Theodericus aep. Colon. ac suffrag.: imponitur summa 6 mil. fl. pro Petro s. Angli card. ad orientem pro unione Grecorum ituro 21 aug. 1420 V 353 19."@la .

:Suffragandioezese a owl:Class ;
    rdfs:label "Suffragandiözese"@de ;
    rdfs:subClassOf :Dioezese ;
    skos:definition "Eine Suffragandiözese ist eine Diözese, die innerhalb einer Kirchenprovinz einer Erzdiözese bzw. einem Metropoliten untergeordnet ist."@la .

:Supplik a owl:Class ;
    rdfs:label "Supplik"@de,
        "supplicatio"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:altLabel "petitio"@la ;
    skos:definition """Das Schriftstück, das an der Kurie von Petenten eingereicht wird, um einen Gnadenerweis/Provisio etc. in Form einer Littera zu erwirken. 

In seltenen Fällen erfolgt die Genehmigung des Gesuchs durch eine Unterschrift direkt auf der Supplik selbst, ohne zusätzliche Ausstellung einer Littera, vgl. Expeditionsmodalität."""@de .

:Supplikenregister_I a owl:Class ;
    rdfs:label "Supplikenregister (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG I"^^xsd:string,
        "RG II"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "S"@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Registri delle Suppliche"^^xsd:string,
        "Reg. Suppl. 44-76"^^xsd:string,
        "Archivio Segreto Vaticano, Registra Supplicationum"@la ;
    skos:definition """Supplikenregister bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Serie beinhaltet an den Papst gerichtete und von ihm genehmigte Suppliken (Bittschriften), die als Grundlage für die spätere Ausfertigung einer Bulle dienten. Sie bilden eine eigene Serie, die eng mit den Vatikanischen, Avignonesischen oder Lateranregistern verknüpft ist. (Fink 1943 S. 38 f.)"""@de .

:Suspension a owl:Class ;
    rdfs:label "Suspension"@de ;
    :stringInRG "suspens."@la ;
    :stringInRGX "suspensio"@la,
        "suspensus"@la ;
    rdfs:subClassOf :Zensurstrafe ;
    skos:definition "\"Amtsenthebung, untersagt die Ausübung der mit einem Amt verbundenen Rechte und Aufgaben, wobei Umfang und Dauer durch Gesetz oder Strafgebot, durch Urteil oder Strafverfügung festgelegt werden können. Hist. ist sie von der härteren →Deposition und →Degradation zu unterscheiden, weil sie dem Geistlichen Kirchenamt und Zugehörigkeit zum Klerus beließ. Schon früh (Can. apost. 15; Nov. 123 c. 1. 2. 10) gab es die S. vom geistl. Amt im Sinne der Enthebung von allen Amtsfunktionen (relative →Ordination). Sie wurde sowohl als Besserungs- als auch als Sühnestrafe (seit dem 8. Jh. auch als Tatstrafe) verhängt. Das Aufkommen der absoluten →Ordination und die Ausbildung und Erweiterung des →Interdikts bewirkten seit dem 12. Jh., daß die S. auf die strafweise Amtsenthebung eingeengt wurde. Erst dadurch wurde sie zu einer reinen Klerikerstrafe. Die seit dem Ende des 11. Jh. eingeführte S. ab officio et beneficio bildete durch den Verlust der Einkünfte zunächst eine Verschärfung der S. ab officio (X 2. 21. 2; X 5. 19.7), seit der Mitte der 12. Jh. ist sie eine eigene Form der S. (X 1. 6. 7, § 3). Die S. ab ordine bewirkte die strafweise Hemmung der Befugnis zur Ausübung von Weihehandlungen und kam erst gegen Ende des 12. Jh. mit der absoluten Ordination auf (X 5. 8. 1). Es gab auch partielle S.en, wie die des Pfarrbesetzungsrechtes oder der Hemmung der Ordinationsbefugnis eines Bf.s. Die S. ex informata conscientia erfolgte durch den eigenen Ordinarius bei geheimen Vergehen ohne Verfahren und Rechtsschutzgarantie. (R. Puza, \"Suspension\", in: LexMA 8, Sp. 332)."@de ;
    skos:example "RG VI 01071: [… ] abol. suspensionis de off. collectorie […]"@la .

:Taufbecken a owl:Class ;
    rdfs:label "Taufbecken"@de ;
    :stringInRGX "fontis baptismalis"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Ein Taufbecken ist ein liturgisches Ausstattungsstück einer Kirche, das zur Spendung der Taufe durch Übergießen mit Wasser dient (vgl. A. Reinle, \"Taufbecken, Taufstein, Fünte\", in: LexMA 8, Sp. 493-494)"@de ;
    skos:example "RG V 08373: […] de transl. fontis baptismalis de d. par. eccl. s. C. ad d. par. eccl. b. Marie Magdalene c. consensu rect. ambarum eccll. […]"@la .

:Taxae_I a owl:Class ;
    rdfs:label "Taxae (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "T"@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Taxae (bullae et registri)"^^xsd:string ;
    skos:definition """Taxae bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Die Serie dokumentiert die Taxen (Gebühren), welche die Petenten für die Besiegelung (Bullierung) und Registrierung ihrer Urkunden entrichten mussten. (Hermann Diener 1971 S. 356 ff.)"""@de .

:Taxator a owl:Class ;
    rdfs:label "Taxator"@de ;
    :stringInRGX "taxator"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Taxator ist ein aus den Kammerbeamten ausgewählter Bediensteter, der in der Bullarie die in der Kanzlei angesetzten Taxen, insbesondere die Bullentaxe, überprüfte. Vgl. RG 3, S. 22*."@de ;
    skos:example "RG VII 01570: Johannes Hof(f)man pauper cler. Herbip. dioc. Andree de Comitibus in plumbo ap. taxatoris fam.: supplic. Andrea de prerog. presencium 23 iun. 1456 S 491 178r."@la .

:Teilzahlung a owl:Class ;
    rdfs:label "Teilzahlung"@de ;
    :stringInRG "pro complemento serv."@la,
        "pro compositione annat."@la,
        "pro integra annat."@la,
        "pro maiori val. annat."@la,
        "pro parte annat."@la,
        "pro residuo ann."@la ;
    rdfs:subClassOf :Zahlungsmodalitaet ;
    skos:definition "Eine Teilzahlung ist eine Zahlung, bei der nur ein Teil der geschuldeten Geldsumme beglichen wird."@de .

:Tesoreria_Segreta_I a owl:Class ;
    rdfs:label "Tesoreria Segreta (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG VI"^^xsd:string,
        "RG VIII"^^xsd:string ;
    :stringInRG "TS"^^xsd:string ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio di Stato di Roma, Fondo Camerale I: Tesoreria Segreta"^^xsd:string ;
    skos:definition """Tesoreria Segreta bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Sie umfasst die Privatschatulle des Papstes, genauer gesagt die Rechnungsbücher aus dem Zeitraum von Dezember 1460 bis März 1464.  (RG VIII S. LVIII f.)"""@de .

:Theologie a owl:Class ;
    rdfs:label "Theologie"@de ;
    :stringInRG "in sacra pagina"@la,
        "in theol."@la,
        "in theologia"@la ;
    rdfs:subClassOf :Studienfach ;
    skos:definition "Theologie ist ein Studienfach, das sich mit der gelehrten Auslegung der Heiligen Schrift, der Lehre von Gott und dem christlichen Glauben sowie deren dogmatischen Grundlagen befasst. An den Universitäten des 13. Jahrhunderts gehörten dazu insbesondere die kontinuierliche Schriftexegese, die Behandlung vorgeschriebener theologischer quaestiones und die Erörterung frei gestellter Fragen aus der Hörerschaft (quaestiones quodlibetales). Vgl. W. H. Principe, „Theologie, A. Westen, II. Entwicklung“, in: LexMA 8, Sp. 651–656."@de ;
    skos:example "RG 4/370: Andreas abb. mon. in Deggingen o. s. Ben. August. dioc. oblig. p. Theodericum de Homelburg bac. in theol. 28 mai. 1418 O 58 56v."@de .

:Thesaurar a owl:Class ;
    rdfs:label "Thesaurar"@de ;
    :stringInRGX "custos"@la ;
    rdfs:subClassOf :Stiftsamt_Leitung ;
    skos:altLabel "Kustos"@de ;
    skos:definition "Ein Thesaurar ist ein kirchlicher Amtsträger, der für den Kirchenschatz und den Vollzug bestimmter liturgischer Vorgänge verantwortlich ist."@de ;
    skos:editorialNote "Der Thesaurar ist vom Kustos im Kloster und vom weltlichen Wächter abzugrenzen; insbesondere ist bei Bezeichnungen wie custos kontextabhängig zu prüfen, ob ein Stiftsamt, ein Klosteramt oder ein weltliches Amt gemeint ist."@de ;
    skos:example "RG IV 02070: Conradus Schnetzer (Snetzer) can. et custos eccl. s. Petri Imbriacen. Constant. dioc. de fruct. in absentia 2 sept. 1420 S 146 150r."@la,
        "RG IV 12544: Petrus Maczude de Lubscowo (Lupscowo; P. M.) acol. pape custos Poznan.: salv. cond. 6 iun 1422 V 354 90."@la .

:Tischgenosse a owl:Class ;
    rdfs:label "Tischgenosse"@de,
        "(continuus) commensalis"@la ;
    :stringInRGX "commensalis"@la ;
    rdfs:subClassOf :Personenzuschreibung ;
    skos:definition "Ein Tischgenosse ist eine Person, die regelmäßig mit einem Kurialen speist."@de ;
    skos:example "Adrianus Martini de Breda Leod. dioc. fam. commensalis Dominici [de Capranica] s. Marie in via lata diac. card.: prov. de benef. Leod. dioc. 26. sept. 1441 ( exped. 17. oct. 41) L 383 190r–191v."@la .

:Titelkirche_Albanen a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Albanen."@de ;
    skos:editorialNote "Titelkirche Kardinalbischof"^^xsd:string .

:Titelkirche_Kardinalbischof a owl:Class ;
    rdfs:label "Titelkirche Kardinalbischof"@de ;
    rdfs:subClassOf :Titelkirche .

:Titelkirche_Kardinaldiakon a owl:Class ;
    rdfs:label "Titelkirche Kardinaldiakon"@de ;
    rdfs:subClassOf :Titelkirche .

:Titelkirche_Kardinalpriester a owl:Class ;
    rdfs:label "Titelkirche Kardinalpriester"@de ;
    rdfs:subClassOf :Titelkirche .

:Titelkirche_Ostien_et_Velletren a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ostien. et Velletren."@de ;
    skos:editorialNote "Titelkirche Kardinalbischof"^^xsd:string .

:Titelkirche_Portuen_et_s_Rufinae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Portuen. et s. Rufinae"@de ;
    skos:editorialNote "Titelkirche Kardinalbischof"^^xsd:string .

:Titelkirche_Praenestin a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Praenestin."@de ;
    skos:editorialNote "Titelkirche Kardinalbischof"^^xsd:string .

:Titelkirche_S_Adriani a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Adriani"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Agathae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Agathae"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Anastasiae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Anastasiae"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Angeli_in_foro_piscium a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Angeli in foro piscium"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Balbinae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Balbinae"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Caeciliae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Caeciliae"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Chrysogoni a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Chrysogoni"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Clementis a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Clementis"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Crucis_in_Jerusalem a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Crucis in Jerusalem"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Cyriaci a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Cyriaci"@de ;
    skos:editorialNote "Titelkirchen Kardinalspriester"^^xsd:string .

:Titelkirche_S_Eustachii a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Eustachii"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Georgii_ad_velum_aureum a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Georgii ad velum aureum"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Laurentii_in_Damaso a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Laurentii in Damaso"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Laurentii_in_Lucina a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Laurentii in Lucina"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Luciae_in_Orthea_Silice a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Luciae in Orthea (Silice)"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Luciae_in_Septemsoliis a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Luciae in Septemsoliis"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Marcelli a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Marcelli"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Marci a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Marci"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Mariae_in_Aquiro a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Mariae in Aquiro"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Mariae_in_Cosmedin a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Mariae in Cosmedin"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Mariae_in_Porticu a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Mariae in Porticu"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Mariae_in_via_lata a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Mariae in via lata"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Mariae_novae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Mariae novae"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Mariae_trans_Tiberim a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Mariae trans Tiberim"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Martini_in_montibus a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Martini in montibus"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Nicolai_ad_inter_imagines a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Nicolai ad (inter) imagines"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Nicolai_in_carcere_Tulliano a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Nicolai in carcere Tulliano"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Petri_ad_vincula a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Petri ad vincula"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Praxedis a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Praxedis"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Priscae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Priscae"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Pudentianae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Pudentianae"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Sabinae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Sabinae"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Sixti a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Sixti"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Stephani_in_Coelio_monte a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Stephani in Coelio monte"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Susannae a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Susannae"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_S_Theodori a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Theodori"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_S_Vitalis a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_S. Vitalis"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_Sabinen a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Sabinen."@de ;
    skos:editorialNote "Titelkirche Kardinalbischof"^^xsd:string .

:Titelkirche_Ss_Cosmae_et_Damiani a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ss. Cosmae et Damiani"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_Ss_IV_Coronatorum a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ss. IV Coronatorum"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_Ss_Joannis_et_Pauli a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ss. Joannis et Pauli"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_Ss_Marcellini_et_Petri a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ss. Marcellini et Petri"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_Ss_Nerei_et_Achillei a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ss. Nerei et Achillei"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_Ss_Sergii_et_Bacchi a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ss. Sergii et Bacchi"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_Ss_Silvestri_et_Martini a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ss. Silvestri et Martini"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_Ss_Viti_et_Modesti a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ss. Viti et Modesti"@de ;
    skos:editorialNote "Titelkirche Kardinaldiakon"^^xsd:string .

:Titelkirche_Ss_XII_Apostolorum a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Ss. XII Apostolorum"@de ;
    skos:editorialNote "Titelkirche Kardinalpriester"^^xsd:string .

:Titelkirche_Tusculan a :Titelkirche,
        owl:NamedIndividual ;
    rdfs:label "Titelkirche_Tusculan."@de ;
    skos:editorialNote "Titelkirche Kardinalbischof"^^xsd:string .

:Tragaltar a owl:Class ;
    rdfs:label "Tragaltar"@de ;
    :stringInRG "alt. port."@la ;
    :stringInRGX "altare port."@la ;
    rdfs:subClassOf :Altar_Objekt ;
    skos:definition """"Das altare portatile (a. mobile, ara portatilis, Tragaltar) war dagegen eine ebenfalls geweihte und mit einem Reliquiengrab ausgestattete kleinere transportable Steinplatte (sog. Altarstein), im 11.-13. Jh. auch in Form eines etwas höheren Kästchens (→Tragaltar) aus geschmücktem Metall mit einer Abdeckung aus Stein (meist Marmor, Halbedelstein o.ä.), doch stets so groß, daß Kelch und Hostienschale (oder die Hostie allein) darauf Platz hatten. Auf einem solchen bewegl. Kleinaltar konnte mangels eines ortsfesten A.s (etwa auf Reisen, daher auch Reisealtar) die Messe überall gefeiert werden."

Source: Lexikon des Mittelalters. Verlag J.B. Metzler, Vol. 1, Sp. 462-463"""@de ;
    skos:example "RG IV 04838: […] lic. facere celebrari sup. alt. port. […]"@la .

:Uebertragung a owl:Class ;
    rdfs:label "Übertragung"@de ;
    :stringInRG "transl."@la ;
    :stringInRGX "translatio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Übertragung oder Versetzung (translatio) ist ein kirchlicher Gnadenakt, durch den ein Recht, eine Zahlung, ein liturgisches oder institutionelles Objekt, eine geistliche Zugehörigkeit oder eine Gnade von einem kirchlich relevanten Kontext in einen anderen überführt wird."@de ;
    skos:editorialNote """Bezieht sich auf Objekte: 
- Rentenzahlung
- Patronatsrecht
- Klosterübertritt
- Präsentationsrecht
- Taufbecken
- Friedhof

Bezieht sich auf Gnaden:
- Ablass

Bezieht sich auf Institutionen (?):
- Stiftskirche"""@de .

:Unbekannter_Prozessausgang a owl:Class ;
    rdfs:label "Unbekannter Prozessausgang"@de ;
    rdfs:subClassOf :Prozessausgang ;
    skos:definition "Der Prozessausgang geht aus dem RG-Eintrag nicht hervor."@de .

:Ungarischer_Gulden a owl:Class ;
    rdfs:label "Ungarischer Gulden"@de,
        "Ungaricalis florenus"@la ;
    :stringInRG "Ung. fl."@la,
        "fl. Ung."@la ;
    rdfs:subClassOf :Gulden ;
    skos:definition "Eine im RG vorkommende Währungseinheit."@de .

:Ungehorsam a owl:Class ;
    rdfs:label "Ungehorsam"@de ;
    :stringInRGX "n. parendo"@la,
        "non parendi"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Ungehorsam bezeichnet als Objekt einer Lizenz die ausdrücklich gewährte Erlaubnis, kirchlichen Vorgesetzten in einem bestimmten, rechtlich begrenzten Zusammenhang nicht gehorchen zu müssen."@de ;
    skos:example "RG I 00015: […] lic. non parendi ordinariis adher. Barth. […]"@la,
        "RG VIII 01345: Georgius (de Baden ) de ducum et marchionum gen. motu pr. m. publ. litt. ap. de n. intitulando Ulricum de Albomonte can. eccl. Meten. el. Meten. et n. parendo eidem 27. mai. 1460 V 502 403v-405r."@la .

:Universitaet_Aix a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Aix"@de ;
    :stringInRG "univ. Aquen."@la ;
    skos:example "RG IX 02467: Jacobus de Ivodio Trever. dioc., o. fr. herem. s. Aug. , in theol. bac. qui in univ. Aquen. ac in univ. Pictaven. gradum mag. in sacra pagina suscipere iuravit sed propter guerras illis in partibus ac etiam propter paupertatem facere n. potest conc. ut in univ. et studio Urbis sive etiam in sacro palat. eiusdem gradum mag. susciperet 11. iul. 1471 Arm. XXXIX, 12 181rs."@la .

:Universitaet_Avignon a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Avignon"@de ;
    :stringInRG "univ. studii Auinionen."@la ;
    skos:example "RG4/7967: Johannes Hugueneti cler. Meten. presb. lic. in leg. bac. in decr. mag. in art. aliquibus annis in concilio Constant. univ. studii Auinionen. representans: prov. de can. c. reserv. preb. Meten., n. o. can. et preb. eccl. b. Marie Rotunde Meten. 27 ian. 1418 L 199 255."@la .

:Universitaet_Basel a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Basel"@de ;
    :stringInRG "univ. Basil."@la ;
    skos:definition "RG VIII 00394: Basil. ( Basilea, Basilice ) Commun. et commun. civit. quib. papa in singulis ss. Felicis et Regule prepos. Thuricen., s. Mauritii in Zofingen Constant., s. Ursi Solodren. Lausan., s. Martini Columbrien. et s. Ursicini de Sancto Ursicino eccl. Basil. dioc. unum can. et unam preb. in qualibet eccl. quos de consensu patron. seu collatorum obtin. possint ad present. cancellarii et rect. univ. Basil. reserv.: de gr. iur. confer. et present. a capit. s. Petri Basil. abdicare ac cancellario et rect. incorp. et reserv. 3. mart. 63 S 561 273rss. Legentes et studentes in stud. gener. de novo instituto : de lic. percip. fruct. in absentia 31. decb. 1459 S 526 196r."@la .

:Universitaet_Bologna a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Bologna"@de ;
    :stringInRG "univ. studii Florentin."@la ;
    skos:example "RG 3/6: Alexius de Strozis o. pred., qui in Bononien. ac in nonnullis aliis Anglie ceterorumque locorum studiis alias licet cursorie pro forma dicti gradus assequenda suum studium perfecit, nuper per Thomam mag. gen. o. pred. . . ad legendum libros sent. in studio Erforden. Magunt. dioc. pro cursu et forma magisterii in s. theol. consequendis deputatus lic. in univ. studii Florentin. prefatum cursum incipiendi 27 nov. 1409 L 137 101."@la .

:Universitaet_England a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_England"@de ;
    :stringInRG "in nonnullis aliis Anglie ceterorumque locorum studiis"@la ;
    skos:example "RG 3/6: Alexius de Strozis o. pred., qui in Bononien. ac in nonnullis aliis Anglie ceterorumque locorum studiis alias licet cursorie pro forma dicti gradus assequenda suum studium perfecit, nuper per Thomam mag. gen. o. pred. . . ad legendum libros sent. in studio Erforden. Magunt. dioc. pro cursu et forma magisterii in s. theol. consequendis deputatus lic. in univ. studii Florentin. prefatum cursum incipiendi 27 nov. 1409 L 137 101."@la .

:Universitaet_Erfurt a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Erfurt"@de ;
    :stringInRG "in studio Erforden."@la ;
    skos:example "RG 3/6: Alexius de Strozis o. pred., qui in Bononien. ac in nonnullis aliis Anglie ceterorumque locorum studiis alias licet cursorie pro forma dicti gradus assequenda suum studium perfecit, nuper per Thomam mag. gen. o. pred. . . ad legendum libros sent. in studio Erforden. Magunt. dioc. pro cursu et forma magisterii in s. theol. consequendis deputatus lic. in univ. studii Florentin. prefatum cursum incipiendi 27 nov. 1409 L 137 101."@la .

:Universitaet_Florenz a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Florenz"@de ;
    :stringInRG "univ. studii Florentin."@la ;
    skos:example "RG 3/6: Alexius de Strozis o. pred., qui in Bononien. ac in nonnullis aliis Anglie ceterorumque locorum studiis alias licet cursorie pro forma dicti gradus assequenda suum studium perfecit, nuper per Thomam mag. gen. o. pred. . . ad legendum libros sent. in studio Erforden. Magunt. dioc. pro cursu et forma magisterii in s. theol. consequendis deputatus lic. in univ. studii Florentin. prefatum cursum incipiendi 27 nov. 1409 L 137 101."@la .

:Universitaet_Freiburg a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Freiburg"@de ;
    :stringInRG "in univ. F. Constant. dioc."@la,
        "univ. in Freiburg"@la ;
    skos:example "RG VIII 01203: Freiburg Rect., doct., mag., licent., bac. necnon scol. in univ. F. Constant. dioc. supplic. ut supra de incorp. eidem univ. in Freiburg, Breisach , Vilingen , Ehingen , Rotenberg , Warthusen , Mettenberg , Winterthaur , Enßhaim Constant. et Basil. dioc. par. eccl. ac alt. in Essedorff Constant. dioc. (que de iur. patron. d. ducis exist. ) congrua portione sup. fruct. perp. vic. inibi instituendis reserv., fiat postquam fuerit erectum stud. et committ. ordinariis 16. decb. 1459 S 528 270rs."@la .

:Universitaet_Greifswald a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Greifswald"@de ;
    :stringInRG "univ. studii op. Gripeswolden."@la ;
    skos:example "RG IX 00785: C(u)onradus Verber cler. Magunt. dioc. in univ. studii op. Gripeswolden. Camin. dioc. existens referens quod olim Herdeyn Agnesen laic. oppidanus Casselen. Magunt. dioc. nonnulla immobilia et al. res ad d. cler. spectantia detinebat, quod desup. litig. coram Hermanno Slupwachter thesaur. Henningi ep. Camin. deinde coram Nicolao scolast. eccl. s. Bartholomei Franckforden. Magunt. dioc. et quod d. laicus necnon Johannes Senger scultetus, Henricus Wingarten , Eghardus Corper proconsules, Henricus de Corbach , Hermannus Tarchow al. Sculteti , Conradus Yken consules et alii eorum complices clerici et laici d. op. Casselen. d. Conradum p. vim et metum iurare compulerunt m. absol. a iuramento et commiss. in partibus 15. febr. 1468 L 660 199vss."@la .

:Universitaet_Heidelberg a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Heidelberg"@de ;
    :stringInRG "univ. studii Heidelberg."@la ;
    skos:example "RG 4/116: Albertus Cleyman (de Bamberga) mag. mag. in art. cantor eccl. s. Ciriaci Nuhusen. e. m. Wormat. qui in univ. studii Heidelberg. Wormat. dioc. p. multos annos legendo et disputando laboravit: de fruct. in absentia et disp. sup. n. residendo 20 iun. 1426 S 199 245r."@la .

:Universitaet_Ingolstadt a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Ingolstadt"@de ;
    :stringInRG "univ. studii op. I. Eistet. dioc."@la ;
    skos:example "RG IX 02558: Ingelstat Ordinarie in univ. studii op. I. Eistet. dioc. legentes : supplic. Ludovico duce Bavarie et com. palatino Rheni assign. pens. ann. 15 m. arg. sup. fruct. par. eccl. s. Martini in Landshuet Frising. dioc. et 15 m. arg. sup. fruct. par. eccl. b. Marie Lanndau Patav. dioc. (simul de iur. patron. d. ducis ) p. Ludovicum Pfragner rect. d. par. eccl. s. Martini et p. Ulricum Sumerstorffer (Sumerstarffer) rect. d. par. eccl. b. Marie (simul 80 m. arg. ) persolvende c. assensu Johannis Lochner can. Ratisbon. utr. iur. doct. procuratoris d. Ludovici Pfragner et d. Ulrici 24. febr. 1470 L 685 261v-263r."@la .

:Universitaet_Koeln a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Köln"@de ;
    :stringInRG "univ. studii Colon."@la ;
    skos:example "RG 3/235: Amplonius de Berka mag. in med. et art. et ad legendum phisicam in univ. studii Colon. per commun. civit. Colon. deput. disp. super lectura phisice etc. ad vitam l mart. 1414 L 172 240."@la .

:Universitaet_Krakau a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Krakau"@de ;
    :stringInRG "univ. studii Cracov."@la ;
    skos:example "RG 3/1780: Paulus Wladimiri scol. Poznan., lic. in decr., ad legend. decr. in univ. studii Cracov. electus absol. a iuram. de non alibi ac in studio Paduan. insignia doctoratus recip. et lic. ea in studio Cracov. suscip. 24 mart. 1411 L 147 144."@la .

:Universitaet_Kurie a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Kurie"@de ;
    :stringInRG "stud. in iure can. in Rom. curia"@la ;
    skos:example "RG VI 02386: Jacobus Petri de Viganowo iun. rect. par. eccl. in Boulz Poznan. dioc. stud. in iure can. in Rom. curia nepos Andree ep. Poznan. : de disp. obtin. benef. incompat. unac. archidiac. Pezewen . in eccl. Poznan. 10. iun. 1452 S 460 11vs, L 482 76rs."@la .

:Universitaet_Leipzig a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Leipzig"@de ;
    :stringInRG "univ. studii Lyptzen."@la ;
    skos:example "RG 4/3099: Fridericus et Wilhelmus marchiones Misnen. et univ. studii Lyptzen. de translatione statuti quod duo can. et preb. Misnen. ad nominationem rect. etc. univ. studii conferri deberent ad eccl. Merseburg. et de iure patron. d. can. et preb. Misnen. quos Johannes Hoffmann mag. in s. pagina et Hermannus Schiffman lic. in s. pagina obtinent ( cass. ) 7 mai. 1418 S 112 161."@la .

:Universitaet_Lissabon a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Lissabon"@de ;
    :stringInRG "univ. stud. Ulixbonen."@la ;
    skos:example "RG 5/56: Adrianus Wilhelmi (I) presb. Traiect. dioc., bac. in theol., ad benef. Lamecen. dioc. (40 l. T. p., c.c. ) p. patron. loci present. cler. (!) Traiect. dioc., cui gr. expect. s.d. 11. mart. 37 conc. est in qua iuxta consuetudinem univ. stud. Ulixbonen. nominatus erat bac. formatus in theol. facult.: de ref. d. prov. de benef. E. c. express. quod simpliciter bac. in theol. est 27. mai. 1439 S 358 251v."@la .

:Universitaet_Loewen a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Löwen"@de ;
    :stringInRG "in studio Lovanien."@la ;
    skos:example "RG V 02536: Heymericus de Campo Heymericus (Henricus, Aymericus) de Campo s. theol. profes., rect. et vicecancellarius univ. stud. Colon. profes. theol., in studio Lovanien. Leod. dioc. in theol. actu regens: de disp. ut suprad. par. eccl. de Roesmalen Leod. dioc. vac. p.o. in R. cur. Petri de Hol fam. pape unac. eccl. Beghinagii in Diest et alt. in eccl. Nivellen. Leod. dioc. retin. val. ad vitam 21. decb. 1443 S 394 45vs."@la .

:Universitaet_Neapel a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Neapel"@de ;
    :stringInRG "univ. Neapoli"@la ;
    skos:example "RG VIII 02855: Johannes Fließ prof. conv. in Wyenna o. pred. Patav. dioc. qui ad univ. Neapoli causa stud. in facult. theol. transmissus in bac. prom. fuit de relax. iuram. quod in nulla al. univ. gradum mag. recip. velit, fiat et recipiat a mag. palat. et expediatur p. breve 10. ian. 1461 S 535 249rs."@la .

:Universitaet_Padua a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Padua"@de ;
    :stringInRG "in studio Paduan."@la ;
    skos:example "RG 3/1780: Paulus Wladimiri scol. Poznan., lic. in decr., ad legend. decr. in univ. studii Cracov. electus absol. a iuram. de non alibi ac in studio Paduan. insignia doctoratus recip. et lic. ea in studio Cracov. suscip. 24 mart. 1411 L 147 144."@la .

:Universitaet_Paris a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Paris"@de ;
    :stringInRG "univ. Parisien."@la ;
    skos:example "RG 1/1283: Henricus Poelman de Arnhem cler. Traiect. dioc. procurator nationis Anglicane in univ. Parisien. de benef. ad coll. cap. eccl. s. Salvatoris Traiect. et ad coll. abb. etc. s. Victoris iuxta Parisius vel ad coll. abb. etc. mon. s. Adelberti Egmonden. Traiect. dioc. S 66 48."@la .

:Universitaet_Pavia a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Pavia"@de ;
    :stringInRG "univ. stud. Papien"@la ;
    skos:example "RG VI 01402: Georgius Hesler cler. Herbip. dioc. rect. univ. stud. Papien .: de disp. obtin. incompat. benef. unac. par. eccl. in Nesselbach Herbip. dioc. 26. nov. 54 S 476 61v, L 492 257rs, l. b. dec. 1454 T 8 89v."@la .

:Universitaet_Perugia a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Perugia"@de ;
    :stringInRG "in univ. Perusina"@la ;
    skos:example "RG 5/397: Antonius de Cuba Ant(h)onius de Cuba cler. Trever. dioc., studens in univ. Perusina in iur. can. de uberiori disp. sup. def. nat. ( p., s. ), quia ex fruct. perp. prebendarie in eccl. s. Ciriaci Nuhusen e.m. Wormat. (8 m. arg. ) sustentari n. potest, quam post perm. pro perp. benef. s. Bartholomei in curia prepos. eccl. Wormat. assec. est 5. aug. 1431 S 270 74rs."@la .

:Universitaet_Poitiers a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Poitiers"@de ;
    :stringInRG "univ. Pictaven."@la ;
    skos:example "RG IX 02467: Jacobus de Ivodio Trever. dioc., o. fr. herem. s. Aug. , in theol. bac. qui in univ. Aquen. ac in univ. Pictaven. gradum mag. in sacra pagina suscipere iuravit sed propter guerras illis in partibus ac etiam propter paupertatem facere n. potest conc. ut in univ. et studio Urbis sive etiam in sacro palat. eiusdem gradum mag. susciperet 11. iul. 1471 Arm. XXXIX, 12 181rs."@la .

:Universitaet_Rom_Stadt a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Rom_Stadt"@de ;
    :stringInRG "univ. stud. Urbis"@la,
        "univ. studii Rome"@la ;
    skos:example "RG 4/3449: Gherardus Kocstede (Kochstede) archidiac. in Pozewalk in eccl. Camin. mag. in art. mag. in art. studens in univ. studii Rome: de lic. retinendi decan. eccl. b. Marie Stetin. Camin. dioc. c. archidiac. Potswoltzen. in eccl. Camin., n. o. can. Camin., can. et preb. in eccl. colleg. b. Marie Colberg., vicar. in par. eccl. b. Marie in Possuwalk, in op. Prenslou, can. et mai. preb. in eccl. colleg. Stetin. sup. quib. litig. 23 mai. 1425 S 185 216v, L 259 29."@la,
        "RG V 04924: Johannes Johannis de Dalen cler. Traiect. dioc., licent. in decr. c. rigore examinis de perinde valere gr. expect. c. prerog. doctoribus et licentiatis in rotulo univ. stud. Urbis s.d. 25. apr. 31 conc. ac si tunc n. in univ. Urbis studens sed licent. in decr. fuisset 31. iul. 1431 S 270 107v."@la .

:Universitaet_Rostock a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Rostock"@de ;
    :stringInRG "univ. studii Rostoken."@la ;
    skos:example "RG 4/721: Arnoldus de Tricht subdiac. mag. in art. et lic. in med. ac salariatus in facultate med. univ. studii Rostoken. de lic. quod n. o. personatu eccl. s. Ypoliti in Wiringia Traiect. dioc. ac ord. subdiac. legere in med. et gradum doct. recipere valeat 22 iun. 1427 S 213 142v."@la .

:Universitaet_Siena a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Siena"@de ;
    :stringInRG "univ. Senarum"@la,
        "univ. Senen."@la ;
    skos:example "RG VIII 02784: Johannes Enolphi (Enolf(f)i, Einolffi, Anolfi) de Wormatia (de Lanste(y)n, Lansteter, de Anstein, de Laniscum, de Lanstein, de Lonsteyn, de Lensteyen) cler. Trever. dioc. motu pr. de can. et preb. eccl. s. Crucis Wratislav. ac capel. XI milium virg. in eccl. b. Marie Magdalene Wratislav. (simul 10 m. arg. ) vac. p. o. Nicolai Verter (Vetter) in univ. Senarum stud. et in eadem civit. defuncti, fiat de can. et preb. 3. sept. 1458 S 511 2v, conc. s. d. 2. sept. 58 V 500 5r."@la,
        "RG VIII 04454: Nicolaus Fabri presb. in univ. Senen. in iur. can. stud. motu pr. prov. de uno s. Martini i. m. et al. s. Ciriaci in Nuhesen e. m. Wormat. eccl. can. c. reserv. preb. 24. nov. 1458 L 540 1r-2v."@la .

:Universitaet_Wien a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Wien"@de ;
    :stringInRG "univ. Wien."@la ;
    skos:example "RG 4/8204: Johannes Lochner cler. Bamberg. stud. in univ. Wien. de (Eberhardo de Wirtemberg supplic. ) disp. sup. def. et. ( rot. ) 19 iul. 1418 S 117 43, L 191 154v."@la .

:Unklare_Gnade a owl:Class ;
    rdfs:label "Unklare Gnade"@de ;
    :stringInRGX "supplic. pro diversis"^^xsd:string,
        "fit gratia"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine unklare Gnade ist ein nicht näher bestimmter oder im Regest nicht eindeutig identifizierbarer päpstlicher Gnadenerweis."@de ;
    skos:example "\"fit gratia\": RG IV 13183: […] fit gr. […]"@la,
        "RG I 01002: […] supplic. pro diversis […]"@la,
        "cassatio gratiae: RG II 06221: Otto de Miltz de mil. gen. cass. gr. ei conc. de dign. vacat. in civ. et dioc. Magunt. 28 mart. 1399 L 69 219."@la .

:Urteil a owl:Class ;
    rdfs:label "Urteil"@de,
        "sententia"@la ;
    :stringInRG "sent."@la,
        "sententia"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Urteil bezeichnet als Klasse die formelle, autoritative Entscheidung einer zuständigen Instanz. Es kann als Referenzpunkt für Gnadenerweise wie Kassation (Aufhebung) oder aggravatio (Verschärfung) dienen."@de ;
    skos:example "RG II 00950: […] m. cass. sent. in d. dioc. propter pecuniarum debita latas […]"@la,
        "RG II 07171: […] m. aggravandi sent. contra Arnoldum Isernhod presb. Zwerin. contra quem ei sunt adiudic. can. et preb. eccl. in Oltzburg Hildesem. dioc. […]"@la .

:Vakanzgrund_Aberkennung a owl:Class ;
    rdfs:label "Vakanzgrund Aberkennung"@de ;
    :stringInRG "vac. p. priv."@la,
        "vacat. p. priv."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen Aberkennung ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil der bisherige Inhaber ihrer aufgrund eines kirchenrechtlich relevanten Vergehens „beraubt“ wurde, in der Regel durch den zuständigen Ordinarius bzw. Ortsbischof. Die Abkürzungen dafür sind vac. p. priv. bzw. vacat. p. priv. Vgl. RG Bearbeitungshinweise, S. 42."@de ;
    skos:example "RG IV 00088: Albricus Petri de Ostrow cler. Gneznen. de conf. par. eccl. in Lubothiin Wladislav. dioc. vac. p. priv. Nagortze vel assec. alterius benef. p. Michaelem 2 oct. 1420 S 147 90v."@la,
        "RG IV 01276: Burkardus Langenbrunner ( al. Nusplinger) presb. Basil. oblig. sup. annat. alt. s. Erhardi in par. eccl. de op. Novicastri Constant. dioc. vacat. p. priv. Ulrici Crutzer 5 mart. 1423 A 2 227r."@la .

:Vakanzgrund_Devolution a owl:Class ;
    rdfs:label "Vakanzgrund Devolution"@de ;
    :stringInRG "vac. p. devol."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen Devolution ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil das Präsentationsrecht vom eigentlich zuständigen Präsentator (Patron, Kleriker, etc.)  auf eine höhere kirchliche Instanz übergegangen ist, etwa aufgrund längerer Untätigkeit des Präsentators. Die Abkürzung dafür ist vac. p. devol.; im RG erscheint sie selten als alleiniger Vakanzgrund und häufig in Kombination mit anderen Vakanzangaben. Vgl. RG Bearbeitungshinweise, S. 42."@de ;
    skos:example "RG V 00914: Burchardus Zegheboden cui s.d. 7. aug. 30 p. Martinum V. par. eccl. in Vlotow Minden. dioc. (8 m. arg. ) vac. p. devol. coll. est c. suppressione iur. coll. mon. monial. in V. o. Cist. o.s.a. 31. aug. 1431 A 6 65v."@la .

:Vakanzgrund_Ehe a owl:Class ;
    rdfs:label "Vakanzgrund Ehe"@de ;
    :stringInRG "vac. p. contract. matrim."@la,
        "vacat. p. contract. matrim."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen Ehe ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil der bisherige Inhaber geheiratet hat. Vgl. RG Bearbeitungshinweise, S. 45."@de .

:Vakanzgrund_Erhebung a owl:Class ;
    rdfs:label "Vakanzgrund Erhebung"@de ;
    :stringInRG "vac. p. prom."@la,
        "vacat. p. prom."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen Erhebung ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil der bisherige Inhaber zum Bischof erhoben wurde. Vgl. RG Bearbeitungshinweise, S. 42."@de ;
    skos:example "RG II 00246: Achacius de Radmansdorf prov. de capella b. Marie in insula prope Wels Aquileg. dioc. vac. p. prom. Ulrici ep. Brixin., n. o. par. eccl. s. Crucis prope Lanstros Aquileg. dioc., 20 sept. 1397 L 43 118."@la,
        "RG IV 00557: Antonius ep. Portuen. card. motu proprio de scolastr. Bamberg. vacat. p. prom. Friderici ep. Bamberg. 9 sept. 1421 S 154 113r, L 217 47v."@la .

:Vakanzgrund_Inkompatibilitaet a owl:Class ;
    rdfs:label "Vakanzgrund Inkompatibilität"@de ;
    :stringInRG "vac. p. assec."@la,
        "vacat. p. assec."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen Inkompatibilität ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil der bisherige Inhaber eine andere, mit ihr unvereinbare Pfründe erworben hat. Vgl. RG Bearbeitungshinweise, S. 45."@de ;
    skos:example "RG V 00112: Albertus Durkop (Dirrkop) presb. Monast. dioc. de vicar. ad alt. b. Katherine in par. eccl. in Halle Osnaburg. dioc. (3 m. arg. ) vacat. p. assec. alterius benef. vig. gr. expect. in forma paup. s.d. 25. apr. 31 p. Arnoldum Potteker 18. ian. 1434 S 293 296rs."@la,
        "RG V 00186: Alexander Johannis cler. Gneznen. dioc., ex utr. de nob. gen. de custod. eccl. Gneznen. (50 m. arg. ) vac. p. assec. decan. eccl. b. Marie Lancicien. Gneznen. dioc. p. Johannem Johannis 1. oct. 1446 S 413 109rs."@la .

:Vakanzgrund_Ordenseintritt a owl:Class ;
    rdfs:label "Vakanzgrund Ordenseintritt"@de ;
    :stringInRG "vac. p. ingr."@la,
        "vacat. p. ingr."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen Ordenseintritt ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil der bisherige Inhaber einem Orden beigetreten ist. Vgl. RG Bearbeitungshinweise, S. 45."@de ;
    skos:example "RG IV 00080: Alardus de Grembosch (Gremsbosch, Grambosch) cler. Leod. de vicar. ad alt. s. N. in eccl. b. Marie e. m. Wesalien. Trever. dioc. vac. p. ingr. rel. Michaelis Layrbecher de Wesalia, n. o. lite sup. par. eccl. in Speel Colon. dioc., vicar. ad alt. s. Ypoliti in eccl. XI mil. virg. Colon. 15 dec. 1421 S 158 269v."@la,
        "RG V 00789: Bertoldus Echter cler. Magunt. dioc. ex utr. de mil. gen. de can. et preb. eccl. Magunt. (14 m. arg. ) vacat. p. ingr. domus o. Cartus. [e.m. Magunt.] Marquardi Prumheym; n.o. can. et preb. eccl. ss. Petri et Alexandri Aschaffinburgen. d. dioc. (12 m. arg. ) 6. aug. 1437 S 338 174vs."@la .

:Vakanzgrund_Resignation a owl:Class ;
    rdfs:label "Vakanzgrund Resignation"@de ;
    :stringInRG "vac. p. dim."@la,
        "vac. p. resign."@la,
        "vac. per liberam resignationem"@la,
        "vacat. p. resign."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen Resignation ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil der bisherige Inhaber auf sie verzichtet. Die Resignation kann als reine Verzichtsleistung erfolgen oder mit der Gewährung einer Pension verbunden sein; zwischen cessio und resignatio wird im RG nicht unterschieden. Vgl. RG Bearbeitungshinweise, S. 42–44."@de ;
    skos:example "RG V 00009: Adam Philippi de Mersen presb. Leod. dioc. de alt. III regum in eccl. s. Servatii Traiect. Leod. dioc. (2 m. arg. ) vac. p. resign. Johannis Pareliis; n.o. alt. s. Agnetis in capel. in Bunde d. dioc. (4 m. arg. ) 5. febr. 1432 S 274 217vs."@la,
        "RG V 00345: Andreas Wirici de Surburg cler. de par. eccl. s. Jacobi in Tenisben Salzeburg. dioc. (16 m. arg. p. ) vacat. p. resign. Nycolai Stuschel presb. Prag. dioc. (qui eam n. possidet) 11. apr. 1439 S 360 151v."@la .

:Vakanzgrund_Tod a owl:Class ;
    rdfs:label "Vakanzgrund Tod"@de ;
    :stringInRG "vac. p. o."@la,
        "vac. p.o."@la,
        "vac. per mort."@la,
        "vac. per ob."@la,
        "vac. per obitum"@la,
        "vacat. p. o."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen Tod ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil der bisherige Inhaber verstorben ist."@de ;
    skos:example "Hugo Ellend cler. Constant. can. Constant.: m. prov. de can. et preb. eccl. ss. Felicis et Regule Thuric. d. dioc. vacat. p. o. Hugonis de Richentallis 27 febr. 1397 L 51 158."@la,
        "RG IV 00003: Abraham cler. Cracov. de conf. par. eccl. in Sandzeiiouicze Gneznen. dioc. vac. p. o. Martini Landach sup. qua litig. contra Paulum de Schorowo cler. 13 sept. 1419 S 131 141v."@la .

:Vakanzgrund_Uebertritt a owl:Class ;
    rdfs:label "Vakanzgrund Übertritt"@de ;
    :stringInRG "vac. per transgr."@la,
        "vac. per transl."@la,
        "vacat. p. transgr."@la,
        "vacat. per transgr."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen Übertritt ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil der bisherige Inhaber eine andere Pfründe übernommen hat."@de ;
    skos:example "RG III 00057: Henricus de Bocholdia al. d. Foet cler. Traiect., mag. in art. bac. in decr. m. prov. super par. eccl. in Bodegrauen Traiect. dioc. vacat. per transgr. Ghiselberti de Lochorst ad decan. eccl. s. Saluatoris Traiect. 9 apr. 1410. L 138 254v."@la .

:Vakanzgrund_anderer_Vakanzgrund a owl:Class ;
    rdfs:label "Vakanzgrund anderer Vakanzgrund"@de ;
    :stringInRGX "vac. ex eo quod rectori par. eccl. d. op. nemo infra temp. present. fuit"@la,
        "vac. quod Conradus Bossinger presb. Constant. sine disp. sup. def. nat. ( s. s.) occupat"@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "„Anderer Vakanzgrund“ bezeichnet einen Vakanzgrund, der sich nicht gut formelhaft erfassen lässt. Im RG werden solche Fälle mit vac. ex eo, quod eingeleitet. Vgl. RG Bearbeitungshinweise, S. 45."@de ;
    skos:example "RG IV 00229: Albertus de Rethem (Rechem, Rothem) cler. Minden. de par. eccl. in Rodneck Brixin. dioc. vac. quod Conradus Bossinger presb. Constant. sine disp. sup. def. nat. ( s. s.) occupat et p. res. Petri Liebinger abbrev., n. o. prov. de can. et sacerd. preb. Eistet. 13 dec. 1429 S 249 239r."@la,
        "RG V 00309: Andreas Radel presb. Salzeburg. dioc. de benef. (de novo fund. ) in capel. b. Marie in Lebaren e.m. op. Hartperg Salzeburg. dioc. (6 m. arg. ) vac. ex eo quod rectori par. eccl. d. op. nemo infra temp. present. fuit 24. ian. 1434 S 292 216vs."@la .

:Vakanzgrund_fehlende_Weihe a owl:Class ;
    rdfs:label "Vakanzgrund fehlende Weihe"@de ;
    :stringInRG "vac. p. n. prom."@la,
        "vacat. p. n. prom."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Vakanz wegen fehlender Weihe ist ein Vakanzgrund, bei dem eine Pfründe frei geworden ist oder frei wird, weil der bisherige Inhaber die erforderlichen Weihen nicht innerhalb der vorgeschriebenen Frist erworben hat. Vgl. RG Bearbeitungshinweise, S. 42."@de ;
    skos:example "RG IV 00025: Adam de Till (Tiill) can. eccl. s. Martini Zeflicen. Colon. dioc. mag. in art. in 23 anno de par. eccl. in Westeruort Traiect. dioc. vac. p. n. prom. Lubberti Hagedorn al. de Till qui ultra 12 annos tenuit et p. res. Gerardi vander Heiden de Elten abbrev., n. o. can. et preb. eccl. s. Martini Zeflicen. Colon. dioc. et def. nat. disp. 5 nov. 1427 S 217 163r."@la .

:Vakanzgrund_unklar a owl:Class ;
    rdfs:label "Vakanzgrund unklar"@de ;
    :stringInRG "certo modo vac."@la ;
    rdfs:subClassOf :Vakanzgrund ;
    skos:definition "Ein unklarer Vakanzgrund ist ein Vakanzgrund, der im RG nicht eindeutig bestimmt oder keiner spezifischeren Vakanzgrundklasse zugeordnet werden kann."@de ;
    skos:example "RG VIII 00099: A(lbertus) de Opathow (Oppothow) rect. par. eccl. s. Trinitatis prope Zamchosch Cracov. dioc. (2 m. arg. ), mag. in med. ac bac. in theol. med. doct. , cler. Cracov. dioc.: de nova prov. de can. et preb. eccl. Gneznen. (20 m. arg. ) certo modo vac. [vel p. resign.?] mag. Schanchkenis de Czochel de quib. Johannes aep. Gneznen. sibi vig. litt. ap. prov. 26. nov. 1461 S 547 39vss."@la .

:Vatikanregister_I a owl:Class ;
    rdfs:label "Vatikanregister (I)"@de ;
    :bezieht_sich_auf_RG-Band "RG I"^^xsd:string,
        "RG II"^^xsd:string,
        "RG III"^^xsd:string,
        "RG IV"^^xsd:string,
        "RG IX"^^xsd:string,
        "RG V"^^xsd:string,
        "RG VI"^^xsd:string,
        "RG VII"^^xsd:string,
        "RG VIII"^^xsd:string,
        "RG X"^^xsd:string ;
    :stringInRG "V"@la ;
    rdfs:subClassOf :Bestaende_aus_Rom ;
    skos:altLabel "Archivio Segreto Vaticano, Registra Vaticana"^^xsd:string,
        "Registra Vaticana"^^xsd:string ;
    skos:definition """Vatikanregister bezeichnet eine kuriale Überlieferungseinheit, deren Inhalt in einem oder mehreren Einträgen des Repertorium Germanicum verarbeitet ist. 

Diese Serie ist die älteste der Kurie und wurde primär von der päpstlichen Kanzlei geführt. Die Dokumente verzeichnen Art und Ort kirchlicher Pfründen sowie den päpstlichen Gnadenerweis. Als Kanzlei- bzw. Bullenregister enthalten sie oft vorangestellte Rubrizellen (zusammenfassende Inhaltsangaben). (Fink 1943 S. 31 f.)"""@de ;
    skos:editorialNote "Im RG I werden diese nochmal in Papierregister und Pergamentregister unterteilt."@de .

:Vereinigung_incorporatio a owl:Class ;
    rdfs:label "Vereinigung (incorporatio)"@de ;
    :stringInRG "incorp."@la ;
    :stringInRGX "incorporatio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Vereinigung (incorporatio) ist die dauerhafte Einverleibung einer geistlichen Institution in eine andere geistliche Institution. Vgl. Bearbeitungshinweise, S. 57."@de ;
    skos:editorialNote "\"Bei Inkorporationen wird diejenige geistliche Institution, welcher eine andere inkorporiert werden soll, an erster Stelle im Dativ genannt, wobei zur besseren Verständlichkeit der Dativ erkennbar gemacht wird (keine Abk.). Die Gründe, warum inkorporiert wird, gehören in den Bereich der Topik (Kriege, Schulden, Naturkatastrophen), sie werden in der Regel nicht aufgenommen. [...] Der Begriff incorp. wird in der Regel nur bei Einverleibung mit dauernder Geltung verwendet. Ist die Einverleibung befristet (z. B. auf Lebenszeit eines Petenten), wird der Terminus unio (ad vitam) verwendet\" (Bearbeitungshinweise, S. 57)."@de ;
    skos:example "RG II 05338: […] licentia incorporandi 2 vicar. in eccl. Lubic., in eccl. b. Jacobi ap., in par. eccl. b. Marie, in eccl. b. Petri ap. principis Lubic. in can. et preb. Lubic. pro sustentatione magistri in theologia […]"@la,
        "RG V 00680: […] de incorp. mense d. mon. (150 l. T. p. ) par. eccl. de Breterlen Lausan. dioc. (40 l. T. p., de iure patron. laic. ) p. 3 leucas a d. mon. distantis […]"@la,
        "cassatio incorporationis: RG II 06577: […] m. cass. incorp. par. eccl. s. Nicolai op. Wismer. Razeburg. dioc. ab Alberto aep. Bremen. iure patr. ab Hinrico Magnopol. duce donato conc. et ab Urbano VI papa conf. […]"@la .

:Vereinigung_unio a owl:Class ;
    rdfs:label "Vereinigung (unio)"@de ;
    :stringInRGX "unio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Vereinigung (unio) ist die befristete Einverleibung einer geistlichen Institution in eine andere geistliche Institution. Vgl. Bearbeitungshinweise, S. 57."@de ;
    skos:example "RG VI 05035: […] unio eccl. Rigen., que fuerat o. s. Aug., d. ord. […]"@la,
        "RG VIII 00596: Castronovo Eccl. s. Michaelis C. : unio"@la .

:Verleihungsrecht_Doktorat a owl:Class ;
    rdfs:label "Verleihungsrecht Doktorat"@de ;
    :stringInRG "licentia doctorandi"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Verleihungsrecht Doktorat bezeichnet das institutionell geregelte Recht, den akademischen Grad eines Doktors zu verleihen."@de ;
    skos:example "RG IV 13013: Rostoc rect. etc. univ. studii Zwerin. dioc.: de conc. quod in casu quo ep. Zwerin. cancellarius studii seu eius deputati iuxta statuta sup. licentia doctorandi requisitus nollet dare licentiam aut dare differet rector c. ep. seu deputato et si ille hoc facere plus debito differet cum 2 seu 3 magistris licentiam concedant ipsisque scolares presententur 28 febr. 1427 S 208 9, L 274 20v."@la .

:Verschaerfungsbescheid a owl:Class ;
    rdfs:label "Verschärfungsbescheid"@de ;
    :stringInRG "aggrav."@la ;
    :stringInRGX "aggravatio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Ein Verschärfungsbescheid ist ein Bescheid, durch den eine bereits verhängte kirchliche Strafe oder ein laufender kirchlicher Gerichtsprozess verschärft wird, insbesondere um den Druck auf eine säumige oder ungehorsame Person zu erhöhen. Vgl. Lange 2016, S. 67f."@de ;
    skos:editorialNote """selten; Bezieht sich auf Objekte:
- Prozess (processus)
- Urteil (sententia)"""@de ;
    skos:example "RG III 00007: Angelus abb. mon. in Runa o. pred. Salzeburg. dioc. m. aggrav. sent. a Castiele abb. mon. de Brondulo Cist. ord. Clugien. dioc. per Innoc. VII. vic. gen. eiusdem ord. constituto latam, quia Albertum abb. mon. in Sitich Cist. ord. Aquileg. dioc. ratione visitationis oppresserat 14 febr. 1410 L 137 246."@la,
        "RG III 01947: […] m. aggrav. suum proc. de debitis contra Euerardum et Wilhelmum Czolinger armig. Patav. dioc., iam per Blasium dec. eccl. Omniumsanctorum in castro Prag. conserv. dicte univ. studii excom. 25 ian. 1411 L 147 41."@la .

:Verschweigen_Geburtsdefekt a owl:Class ;
    rdfs:label "Verschweigen Geburtsdefekt"@de ;
    :stringInRGX "def. nat. ( p., s. ) tacendi"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Verschweigen Geburtsdefekt bezeichnet die durch Lizenz oder einen anderen Gnadenerweis gewährte Erlaubnis, einen Geburtsmangel (defectus natalium) künftig nicht offenlegen zu müssen."@de ;
    skos:example "RG V 03497: […] de lic. deinceps disp. sup. def. nat. ( p., s. ) tacendi […]"@la .

:Versoehnung a owl:Class ;
    rdfs:label "Versöhnung"@de,
        "reconciliatio"@la ;
    :stringInRGX "reconciliandi"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition """Die Vollmacht zur Wiederherstellung kirchlicher Reinheit oder Gemeinschaft, sei es durch die rituelle Reinigung verunreinigter Kirchenräume oder durch die Reintegration von Personen in die Kirche.

"Bei Verunreinigung von Kirchenräumen (effusio sanguinis, seminis) wird die Möglichkeit der rituellen Reinigung eingeräumt. Kommt sehr selten vor." (Bearbeitungshinweise, S. 61)"""@de ;
    skos:example "RG III 00353: […] fac. reconciliandi adher. Ang. in dioc. Verden. […]"@la,
        "RG IX 05308: […] de fac. reconciliandi d. eccl. et eius cimit. […]"@la .

:Vizedominus a owl:Class ;
    rdfs:label "Vizedominus"@de ;
    :stringInRGX "vicedominus"@la ;
    rdfs:subClassOf :Stiftsamt_Leitung ;
    skos:definition "Ein Vizedominus ist ein Leitungsamt in einem Dom- oder Stiftskapitel, das mit eigenem Sondereinkommen verbunden sein konnte. Die Bezeichnung ist nur in bestimmten Domstiften belegt, etwa in Magdeburg, Münster oder Kammin, und gehörte nicht überall zur Ämterstruktur eines Kapitels."@de ;
    skos:example "RG II 04939: Johannes Stalberch bac. in decr. vic. ad alt. s. Silvestri in eccl. s. Marie Halberstad.: m. conf. thesaur. Halberstad. sup. qua litig. contra Johannem de Hartesrode can. Halberstad. intrusum in vicedominatum d. eccl. […]"@la,
        "RG II 09176: Johannes Prentout can. eccl. s. Crucis Leod. prov. de vicedominatu in eccl. Magdeburg. vac. p. prom. Walteri el. Merseburg. 21 mart. 1407 L 132 45."@la .

:Vizekamerar a owl:Class ;
    rdfs:label "Vizekamerar"@de ;
    :stringInRGX "camer. ap. off. regens"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Vizekamerar ist der Vertreter des päpstlichen Kamerars in der Apostolischen Kammer. Er begegnet auch unter Bezeichnungen wie regens officium camerarii oder locum tenens camere, die meist zu vicecamerarius vereinfacht werden. Vgl. RG 3, S. 27*."@de ;
    skos:example "RG III 02149: Guillelmus ep. Lausan. de nob. gen. camer. ap. off. regens, nuntius ad Sigismundum in Rom. el. et Vngarie regem ac ad partes Alamannie in negotiis de celebratione concilii destin. fac. recip. quascumque summas pecunie ad cam. ap. spectant., etiam illas, que per Johannem de Montepolitiano doct. utr. iuris et Bartholomeum de Lante de Pisis decr. doct. nuntios ad civit. Constant. destin. ex commissione sunt recollecte 20 iun. 1414 V 346 133."@la .

:Vizekanzler_Weltlich a owl:Class ;
    rdfs:label "Vizekanzler Weltlich"@de ;
    :stringInRGX "vicecancellarius"@la ;
    rdfs:subClassOf :Herrschaftsnahe_Verwaltungs-_und_Hofaemter ;
    skos:definition "Ein weltlicher Vizekanzler ist ein Amtsträger der Herrscherkanzlei, der als ständiger Leiter oder Stellvertreter des Kanzlers eingesetzt werden konnte, wenn der Kanzler vom Hof abwesend war oder das Kanzleramt vakant blieb. Im Reich wurde die Bezeichnung Vizekanzler, die wohl nach dem Vorbild der päpstlichen Kanzlei gebildet wurde, besonders bei Kanzleivakanz fallweise von Protonotaren geführt, ohne zunächst ein eigenes Amt zu bilden; daneben erscheint auch die Bezeichnung Unterkanzler. Ein dauerhaftes Reichsvizekanzleramt entstand erst nach dem Tod Maximilians I. (1519), als Karl V. dem Mainzer Erzkanzler das Recht zur Ernennung eines Reichsvizekanzlers einräumte. Vgl. Csendes, „Vizekanzler, I. Deutsches Reich“, in: LexMA 8, Sp. 1787–1788."@de ;
    skos:editorialNote "Achtung: Das Amt des Vizekanzlers taucht an der Kurie, in weltlichen Kanzleien und Universitäten auf."@la ;
    skos:example "RG V 02114: Georgius Stubayr (Stubier, Stubiar, Stubar) presb., rect. par. eccl. in Gretz Salzeburg. dioc. prothonot. et vicecancellarius aule ducalis Austrie, <qui ad senium vergit>: de lic. elig. confess. et de nova prov. de suprad. par. eccl. in G. (quam possidet) 13. oct. 31 S 271 216v, 10. febr. 1432 S 275 24v."@la,
        "RG V 02536: Heymericus de Campo Heymericus (Henricus, Aymericus) de Campo s. theol. profes., rect. et vicecancellarius univ. stud. Colon. […]"@la .

:Vizekanzler_der_Kurie a owl:Class ;
    rdfs:label "Vizekanzler der Kurie"@de ;
    :stringInRG "vicecanc."@la ;
    :stringInRGX "R. e. vicecanc."@la,
        "vicecancellarius"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Der Vizekanzler der Kurie ist der leitende Amtsträger der Apostolischen Kanzlei, nachdem das Amt des Kanzlers seit 1216 nicht mehr dauerhaft besetzt wurde. Aus der ursprünglichen Stellvertretung des Kanzlers entwickelte sich damit die faktische Leitung der Kanzlei; seit 1312 konnte der Vizekanzler seinerseits durch den regens cancellariam vertreten werden, seit 1320 stand er regelmäßig im Kardinalsrang. Zu seinen Aufgaben gehörten die Leitung des Kanzleibetriebs, die Freigabe unbeanstandeter Urkunden zur Bullarie, die Signatur und Datierung bestimmter Suppliken, die Ausstellung der Contracedula bei Konsistorialprovisionen sowie die Ernennung von Kanzleipersonal, sofern diese nicht dem Papst vorbehalten war. Vgl. Th. Frenz, „Vizekanzler“, in: LexMA 8, Sp. 1788."@de ;
    skos:example "RG II 01780: Franciscus Penestrinus card. ep. R. e. vicecancellarius prep. eccl. b. Marie Erford. Magunt. dioc. […]"@la .

:Viztum a owl:Class ;
    rdfs:label "Viztum"@de,
        "vicedominus"@la ;
    :stringInRG "vicedom."@la ;
    rdfs:subClassOf :Herrschaftsnahe_Verwaltungs-_und_Hofaemter ;
    skos:definition "Ein Viztum ist ein weltlicher Amtsträger, der als Sachwalter weltlicher, insbesondere wirtschaftlicher Belange von Klöstern und Stiften auftreten konnte. Innerhalb kirchlicher Immunitäten konnte er weitreichende jurisdiktionelle Kompetenzen besitzen; außerdem konnte der Begriff auch landesherrliche Vertreter oder Beamte mit administrativen, gerichtlichen, militärischen oder finanzverwaltenden Aufgaben bezeichnen. Vgl. Kreiker, „Viztum (Weltlicher Bereich)“, in: LexMA 8, Sp. 1621–1622."@de ;
    skos:example "RG III 01177: Johannes de Degenberg mil. vicedom. de Amberga Ratisbon. dioc. de locis interdictis 17 mart. 1412 L 159 196."@la,
        "RG VI 00681: Keffring par. eccl. ss. Michaelis et Wenceslai Ratisbon. dioc. : supplic. Theoderico de Stauff mil. vicedom. infer. Bavarie ambasiatore Alberti ducis Bavarie ad papam de relax. 10 an. Fiat de 7 an. 8. oct. 1451 S 454 209r."@la,
        "RG VIII 01429: Georgius Rayner vicedom. civit. Laibac. de lic. fund. benef. ad alt. s. Bernhardini in par. eccl. b. Marie in Stain Aquileg. dioc. c. consensu rect. d. eccl. et reserv. iur. present. 2. iul. 1463 S 564 171rs."@la .

:Vollmachtenuebertragung a owl:Class ;
    rdfs:label "Vollmachtenübertragung"@de ;
    :stringInRG "fac."@la,
        "facult."@la ;
    :stringInRGX "facultas"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Vollmachtenübertragung ist die päpstliche oder bischöfliche Verleihung besonderer Vollmachten (facultates) zur Vornahme bestimmter Gnadenerweise oder kirchlicher Handlungen."@de ;
    skos:editorialNote """Bezieht sich auf Gnadenerweise:
- Aufhebung (abolitio)
- Absolution
- Erlaubnis (concessio)
- Dispens
- Plenarablass
- Pfründenvergabe

Bezieht sich auf Objekt:
- Klosterreform
- Versöhnung
- Pfründenresignationsempfang

I.d.R. wird im RG für die Vollmachtenübertragung der Begriff facultas verwendet, es findet sich aber auch Erlaubnis (licentia) als synonym: 

Conradus ep. Meten. de lic. absol. servitores suos ab reserv. ap. sedi; de lic. conferendi tab. 10 personis; de lic. recipiendi in monasteria sue dioc. 3 iul. 1428 S 227 101v."""@de ;
    skos:example "RG V 00297: Andreas de Palatio archipresb. eccl. de Monticulo Parmen. dioc., cubic. pape et nuntius pape in regnis Polonie et Bohemie facult. disp. sup. matrim. 29. febr. 44 [31. mart. 1444] V 376 64vs."@la .

:Vollzahlung a owl:Class ;
    rdfs:label "Vollzahlung"@de ;
    rdfs:subClassOf :Zahlungsmodalitaet ;
    skos:definition "Eine Vollzahlung ist eine Zahlung, bei der die gesamte geschuldete Geldsumme beglichen wird."@de ;
    skos:editorialNote "Eine Zahlung ist in der Regel als vollständige Zahlung zu betrachten, es sei denn es gibt den Hinweis auf Teilzahlung. Vgl. RG Bearbeitungshinweise, S. 72."@de .

:Wahl a owl:Class ;
    rdfs:label "Wahl"@de ;
    :stringInRG "elect."@la ;
    :stringInRGX "electio"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Wahl bezeichnet als Klasse das Verfahren, durch das eine Person durch ein hierzu berechtigtes Gremium in ein Amt eingesetzt wird und dessen Ergebnis als Bezugspunkt für Maßnahmen wie Bestätigung oder Kassation dienen kann."@de ;
    skos:example "RG III 00003: Albertns el. Ratisbon. prov. post elect. capit. super eccl. Ratisbon. vac. per ob. Johannis 24 iul. 1409 C 1 4, Ind. 323 127."@la,
        "RG III 00414: […] cum cass. elect. Andree Rugeleri […]"@la .

:Weihbischof a owl:Class ;
    rdfs:label "Weihbischof"@de ;
    rdfs:subClassOf :Bischof ;
    skos:definition "Ein Weihbischof ist ein Titularbischof, der einem Diözesanbischof bei der Ausübung der bischöflichen Weihegewalt zur Seite steht und für die iura pontificalia zuständig ist, also für Amtshandlungen, die nur von einem konsekrierten Bischof vollzogen werden können. Er gehört nicht dem Domkapitel an, erhält seine Einkünfte vom Diözesanbischof und wird vom Papst ernannt. Vgl. Puza, „Weihbischof“, in: LexMA 8, Sp. 2104."@de ;
    skos:example "RG III 01001: Hermannus Swab ord. Herem. mag. in theol. presb. prov. super eccl. Nicopol. l sept. 1413 L 174 203."@la .

:Weihe_Aufschub a owl:Class ;
    rdfs:label "Weihe Aufschub"@de ;
    :stringInRG "de n. prom."@la,
        "super receptione ordinis"@la ;
    :stringInRGX "de non promovendo"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Sondererlaubnis, eine Weihe, die eigentlich innerhalb einer gewissen Zeit empfangen werden muss, aufzuschieben."@de ;
    skos:example "RG I 00782: […] cum disp. de non promovendo ad sacros ordines […]"@la,
        "RG I 01071: [...] disp. super receptione ordinis presb. ad. biennium ratione dicte eccl. […]"@la,
        "RG V 00013: […] de n. prom. ad 7 an. in stud. […]"@la .

:Weihe_Beschleunigung a owl:Class ;
    rdfs:label "Weihe Beschleunigung"@de ;
    :stringInRG "extra temp."@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"Der Erwerb einer Pfründe mit Seelsorgeverpflichtung ist in der Regel mit der Vorschrift verbunden, innerhalb einer bestimmten Frist - meist wird ein Jahr genannt - die höheren Weihen zu empfangen. Um dies rascher als nach dem kanonisch festgelegten Zeitplan tun zu können, gab es die Möglichkeit, sich in Rom durch einen dazu bevollmächtigten Antistes (weiheberechtigten Bischof oder Abt) innerhalb weniger Tage die erforderlichen Weihen erteilen zu lassen. Der genaue Inhalt des Formulars de promovendo enthält dementsprechend die Bitte, einen an der Kurie (selten: etiam extra eam) residierenden Bischof zu bevollmächtigen, den Supplikanten auch außerhalb der vorgeschriebenen Fristen zu promovieren\" (Bearbeitungshinweise, S. 62)."@de ;
    skos:example "RG IV 00015: […] de lic. recip. ord. in curia extra temp. […]"@la,
        "RG IX 02794: […] referens quod disp. obtin. de prom. ad omnes ord. extra temp. […]"@la .

:Weihe_Gebaeude a owl:Class ;
    rdfs:label "Weihe Gebäude"@de ;
    :stringInRGX "consecrandi capellam"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Die Weihe eines Gebäudes bezeichnet den kirchlichen Akt, durch den ein Gebäude dauerhaft einem sakralen Zweck bestimmt und für den liturgischen Gebrauch geweiht wird."@de ;
    skos:example "RG II 00986: […] licentia consecrandi capellam […] de novo constructam […]"@la .

:Weihetitel a owl:Class ;
    rdfs:label "Weihetitel"@de ;
    :stringInRG "tit."@la,
        "titulum"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"heißt heute, daß die →Weihe auf einen bestimmten Titel erfolgen muß, was soviel wie Unterhaltstitel bedeutet. Seit →Chalkedon (451, c.6) steht der Grundsatz fest, daß die Weihe nur auf ein bestimmtes Kirchenamt, also nur zugleich als Anstellung erfolgen darf. Titel bedeutet dabei Kirche oder Pfarre im heutigen Sinn. Das Wort titulus wurde zur Bezeichnung für Kirchenamt. Gleichzeitig war damit für den Unterhalt des Klerikers gesorgt. Die Entstehung des heutigen W.rechts bzw. dessen Entwicklung hängt eng mit der Ablösung der relativen Ordination durch die absolute Ordination zusammen. Die Ursachen waren verschiedener Art (→Eigenkirchenwesen, Benefizialwesen [→Beneficium], Zunahme der clerici acephali). Noch bei Gratian ist die absolute Ordination mit Nichtigkeitssanktionen versehen (D. 70 c. 1). Die Wende kommt im 12. Jh. durch Alexander III. (III. →Laterankonzil c. 5) und Innozenz III. Die Bf.e wurden zum Unterhalt dieser, von ihnen absolut geweihten Personen verpflichtet, außer der Geweihte konnte sich selbst versorgen. Weihe und Anstellung waren nun zwei getrennte, relevante Tatsachen. Der W. wurde nun zur Versorgungsgrundlage und als solche Weihevoraussetzung. Der Amtscharakter des Titels trat in den Hintergrund. Drei W. entstanden. Zeitl. zuerst der titulus beneficii. Ihm zur Seite trat der titulus patrimonii, die Versorgung durch eigenes Vermögen, seit dem Beginn des 13. Jh. Dieser Titel wurde zeitweilig sogar zur Regel. Gegen das 15. Jh. entsteht dann noch ein weiterer Titel, der titulus pensionis.\" (R. Puza, \"Weihetitel\", in: LexMA 8, Sp. 2109)."@de ;
    skos:example "RG 9/122: Albertus de Zolcuuo cler. et cap. capel. ad alt. 11000 virg. in par. eccl. Conceptionis b. Marie virg. Poznan. dioc. [!] et Mathias de Gogoleuuo pleb. pleban. eccl. s. Stanislai d. dioc. [!] ac Martinus de Brzysseuuo acol. d. dioc. titulum sup. par. eccl. sive hosp. nunc. in Gostin Poznan. dioc. habens (cuius rect. Johannes Clocek est) de prom. ad omnes ord. extra temp., sola sign. 28. iul. 1466 S 598 169rs."@la .

:Weihgenehmigung a owl:Class ;
    rdfs:label "Weihgenehmigung"@de,
        "littera dimissoralis"@la ;
    :stringInRG "dimissoriales"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Weihgenehmigung ist die Erlaubnis für einen in Rom geweihten Kleriker, weitere Weihegrade nicht in Rom, sondern in partibus zu empfangen. Vgl. RG Bearbeitungshinweise, S. 76."@de ;
    skos:example "Georgius Sturum acol. Laibac. dioc. ad primam tonsuram, ad acolit. et al. min. ord. in cur. prom.: litt. dimissoriales sup. prom. ad al. ord. 28.mart.75 F 6 197v"@la,
        "RG IV 07981: Johannes Hwner cler. Patav. expediuntur dimissoriales 14 mai. 1426 F 1 17v."@la .

:Weihurkunde a owl:Class ;
    rdfs:label "Weihurkunde"@de ;
    :stringInRG "litt. testimonialis"@la ;
    :stringInRGX "littera testimonialis"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Eine Weihurkunde (littere testimoniales) ist eine urkundliche Bescheinigung einer erfolgten Weihe, in der in der Regel die in Rom empfangenen Weihegrade sowie Datum und Ort der Weihe festgehalten werden. Vgl. RG Bearbeitungshinweise, S. 76. \"Ein Notar war zur Stelle, um die Kandidaten namentlich aufzurufen und um nach der Zeremonie die vollzogene Weihe in Form einer sog. littera testimonialis bzw. (littera) formata zu beurkunden. Einem Kammerkleriker oblag es, die littere formate in den Registern der gleichnamigen Serie (in stark gekürzter Form) zu kopieren.\" (Andreas Rehberg, Deutsche Weihekandidaten in Rom am Vorabend der Reformation, 2005; in: FS Brigide Schwarz, p. 277-305, hier: S. 280)."@de ;
    skos:example "RG II 01914: Fredericus Rese cler. Magunt. in palat. in officio foliarie serviens littera testimonialis […]"@la,
        "RG IV 03763: […] litt. testimonialis quod tempore Bonifatii IX collector Colon. Meten. Monast. Minden. et Osnaburg. fuerat 27 iun. 1423 DC 7 284v."@la .

:Weltliche_Kanzlei a owl:Class ;
    rdfs:label "Weltliche Kanzlei"@de ;
    rdfs:subClassOf :Weltliche_Institution ;
    skos:definition "Eine weltliche Kanzlei ist eine herrschaftliche, landesherrliche oder städtische Institution zur Ausstellung, Beglaubigung und Verwaltung von Urkunden und anderem Schriftgut. Seit dem ausgehenden 12. Jahrhundert nahm ihre Bedeutung mit wachsender Schriftlichkeit zu; im Spätmittelalter wurde die Hofkanzlei zu einem Bestandteil weltlicher Herrschaftsorganisation, während landesherrliche und städtische Kanzleien zentrale Verwaltungs- und Beurkundungsfunktionen übernahmen. Vgl. Csendes, „Kanzlei, Kanzler“, in: LexMA 5, Sp. 910–912."@de .

:Weltliches_Recht a owl:Class ;
    rdfs:label "Weltliches Recht"@de ;
    :stringInRG "in iure civili"@la,
        "in leg."@la,
        "in legibus"@la ;
    rdfs:subClassOf :Recht ;
    skos:definition "Weltliches Recht bezeichnet als Studienfach den gelehrten Bereich, der sich mit der systematischen Lehre und Auslegung des nichtkirchlichen Rechts befasst."@de ;
    skos:example "RG 4/77: Alardus de Aelst (Goeswini de Aelst) cler. Traiect. bac. in leg.: de uberiori disp. sup. def. nat. ( c. c. ), n. o. vicar. in eccl. s. Petri Traiect. 12 apr. 1429 S 240 61r."@de .

:Wilhelmiten a owl:Class ;
    rdfs:label "Wilhelmiten"@de ;
    :stringInRG "o. S. Wilhelmi"@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Wilhelmiten sind ein religiöser Orden. \"Der Orden der Wilhelmiten entwickelte sich aus einer in der Mitte des 12. Jahrhunderts entstandenen toskanischen Eremitengemeinschaft. Diese wurde später fälschlicherweise auf Herzog Wilhelm IX. von Aquitanien zurückgeführt. Die Ordensmitglieder lebten nach der Benediktregel und nach am Vorbild des Zisterzienserordens ausgerichteten Konstitutionen. Während in den ländlich gelegenen Klöstern der ursprüngliche eremitisch-monastische Lebensstil beibehalten wurde, passten sich die städtischen Niederlassungen dem der Mendikanten an. 1266 wurde ihre Eigenständigkeit von Clemens IV. bestätigt. Seit dem 13. Jahrhundert breiteten sie sich auch nördlich der Alpen aus. In Nordwesteuropa bestand der Orden bis zum Ende des 19. Jahrhunderts.Die Wilhelmiten betreuten auch Frauenklöster und Beginenkonvente; diese gehörten nicht zum Orden, auch wenn sie umgangssprachlich manchmal als \"Wilhelmitinnen\" bezeichnet werden.\" (https://database.factgrid.de/wiki/Item:Q640739)"@de .

:Zahlung_der_Kollektoren a owl:Class ;
    rdfs:label "Zahlung der Kollektoren"@de ;
    :stringInRGX "collect.: solv."@la ;
    rdfs:subClassOf :Person_zahlt_Geld_an_Kammer ;
    skos:definition "Zahlung der Kollektoren bezeichnet den Zahlungsanlass, bei dem kirchliche Kollektoren die von ihnen eingezogenen Gelder bei der päpstlichen Kammer abliefern. Vgl. RG Bearbeitungshinweise, S. 74-75 (zum Fondo Camerale)."@de ;
    skos:example "Marinus de Frigeno sed. ap. prothonot. in regno Dacie etc. et collect.: solv. 723 fl. adc. ex d. collectoria p. manus soc. de Spinellis 9.nov.75 FC I 846 213r"@la .

:Zahlung_der_durch_Indulgenzien_eingenommenen_Gelder a owl:Class ;
    rdfs:label "Zahlung der durch Indulgenzien eingenommenen Gelder"@de ;
    :stringInRGX "1000 fl. adc. in auro (ex summa 2000 fl. collecta p. Lucam de Tolentis ep. Sibenicen. olim nunt. ap. ad colligendas pecunias indulg."@la,
        "solv. 541 fl. adc. ex oblationibus et elemosinis collectis in d. eccl. ratione indulg."@la ;
    rdfs:subClassOf :Person_zahlt_Geld_an_Kammer ;
    skos:definition "Zahlung der durch Indulgenzien eingenommenen Gelder bezeichnet den Zahlungsanlass, bei dem die aus Ablässen stammenden Einnahmen bei der päpstlichen Kammer eingezahlt werden. Vgl. RG Bearbeitungshinweise, S. 74-75 (zum Fondo Camerale)."@de ;
    skos:example "Guillermus ep. Eistet. ac dec. et capit. Novicollegii b. Marie necnon consules et proconsules civ. Eistet.: solv. 541 fl. adc. ex oblationibus et elemosinis collectis in d. eccl. ratione indulg. p. papam conc. p. manus Henrici Schonleben can. Eistet. 10.iul.80 FC 1130 71r"@la,
        "[Marcus] card. s. Marci in partibus Germanie sed. ap. legatus: recip. (p. Franciscum de Auprimo et Andreolum de Sammato secretarios eius) 1000 fl. adc. in auro (ex summa 2000 fl. collecta p. Lucam de Tolentis ep. Sibenicen. olim nunt. ap. ad colligendas pecunias indulg. in dominiis ducis Burgundie conc.) 21.oct.74 FC I 846 115v"@la .

:Zahlung_fuer_Ablasssiegel a owl:Class ;
    rdfs:label "Zahlung für Ablasssiegel"@de ;
    :stringInRG "pro sigillo remissionis"@la ;
    rdfs:subClassOf :Zahlung_fuer_Besiegelung ;
    skos:definition "Zahlung für Ablasssiegel bezeichnet den Zahlungsanlass, bei dem für die Siegelung einer Urkunde über die Gewährung eines Ablasses eine Gebühr entrichtet wird."@de ;
    skos:example "RG V 08155: Rudolphus (Radulphus, Rodolphus) (Wolffinger) abb. Maristelle monach. mon. Maristelle <al. (in) Vetingen (Wentingen)> o. Cist. Constant. dioc. oblig. p. Henricum Roraw abbrev. 12. apr. 34 OS 64 193r, OS 70 108v, remissio solut. commun. serv. et min. 22. apr. 34 Q 1118 145v, solv. 1 fl. pro sigillo remissionis 26. apr. 34 SM 2 69r, solv. 5 fl. 45 sol. pro min. serv. 28. apr. 34 SM 2 9v, solv. 5 fl. pro sacris 28. apr. 34 SM 2 36v, solv. 3 fl. 16 sol. 8 den. pro subdiacon. 28. apr. 34 SM 2 138v, solv. 116 fl. 33 sol. 4 den. pro commun. et min. serv. p.m. Cosme et Laurentii de Medicis 9. mart. 1437 OS 74 96v."@la .

:Zahlung_fuer_Absolutionssiegel a owl:Class ;
    rdfs:label "Zahlung für Absolutionssiegel"@de ;
    :stringInRG "pro sigillo absolutionis"@la ;
    rdfs:subClassOf :Zahlung_fuer_Besiegelung ;
    skos:definition "Zahlung für Absolutionssiegel bezeichnet den Zahlungsanlass, bei dem für die Siegelung einer Urkunde über die Erteilung der Absolution eine Gebühr entrichtet wird."@de ;
    skos:example "Albertus (de Buchenaw) abb. mon. Hersfelden. o. s. Ben. Magunt. dioc. solv. pro sigillo absolutionis 3 fl. 6. dec. 1419 SM 1 92r."@la .

:Zahlung_fuer_Aufschubsiegel a owl:Class ;
    rdfs:label "Zahlung für Aufschubsiegel"@de ;
    :stringInRG "pro sigillo dilationis"@la,
        "pro sigillo pro dilatione"@la,
        "pro sigillo prorog."@la ;
    rdfs:subClassOf :Zahlung_fuer_Besiegelung ;
    skos:definition "Zahlung für Aufschubsiegel bezeichnet den Zahlungsanlass, bei dem für die Siegelung einer Urkunde über einen bewilligten Aufschub oder eine Fristverlängerung eine Gebühr entrichtet wird."@de ;
    skos:example "RG V 06880: Nicodemus [della Scala] ep. Frising. [cui s.d. 20. mart. 33 prov. fuit de eccl. Frising.] solv. 1 fl. pro sigillo pro dilatione iun. 1431 SM 2 60r."@la .

:Zahlung_fuer_Auslagen_und_Entsendungen a owl:Class ;
    rdfs:label "Zahlung für Auslagen und Entsendungen"@de ;
    :stringInRGX "recip. 200 fl. pro expensis in d. nuntiatione"@la ;
    rdfs:subClassOf :Kammer_zahlt_Geld_an_Person ;
    skos:definition "Zahlungen für Auslagen und Entsendungen bezeichnet den Zahlungsanlass der Erstattung oder Finanzierung von Kosten durch die Kammer, die einem Petenten im Zusammenhang mit Reisen, Entsendungen oder sonstigen Beauftragungen entstanden sind oder entstehen."@de ;
    skos:example "Alexander ep. Forlivien.: recip. 250 fl. adc. pro residuo et complemento solut. viatici et expensarum quas fecit eundo in Germaniam et redeundo 6.decb.74 FC I 846 127v - nunt. ap. ad partes Germanie: recip. 40 fl. adc. 22.ian.75 FC I 846 136v - recip. 200 fl. pro expensis in d. nuntiatione 24.aug.75 FC I 846 199r"@la,
        "Cillinus ep. Pergamen. missus ad partes Germanie ad ep. Forlivien.: recip. 26 fl. 3 baiocos 26.aug.75 FC I 846 199r"@la .

:Zahlung_fuer_Bulle a owl:Class ;
    rdfs:label "Zahlung für Bulle"@de ;
    :stringInRGX "solv. 30 fl. pro exped. bullarum"@la ;
    rdfs:subClassOf :Person_zahlt_Geld_an_Kammer ;
    skos:definition "Zahlung für Bulle bezeichnet den Zahlungsanlass der Entrichtung einer Gebühr für die Ausstellung einer päpstlichen Bulle."@de ;
    skos:example "Balduinus (de Wenden) prior mon. s. Michaelis Lunenborg. o. s. Ben. Verden. dioc. presb. decr. doct. solv. 30 fl. pro exped. bullarum abbatie s. Michaelis Lunenburg. p. Hermannum prothon. 25 mart. 1419 SM 1 5r. (RG IV 00778)"@la .

:Zahlung_fuer_Quittungssiegel a owl:Class ;
    rdfs:label "Zahlung für Quittungssiegel"@de ;
    :stringInRG "pro sigillo quitantiae"@la,
        "pro sigillo quitantie"@la,
        "pro sigillo quitt."@la,
        "pro sigillo quittantie"@la ;
    rdfs:subClassOf :Zahlung_fuer_Besiegelung ;
    skos:definition "Geldzahlung für die Besiegelung einer Quittung."@de ;
    skos:example "RG IV 03524: Gerardus prior mon. Montissereni o. s. Aug. Magdeburg. dioc. solv. 1 fl. pro sigillo quitantie serv. 20 dec. 1422 SM 1 39v."@la .

:Zahlung_fuer_Urkundensiegel a owl:Class ;
    rdfs:label "Zahlung für Urkundensiegel"@de ;
    :stringInRG "pro sigillo litt."@la ;
    rdfs:subClassOf :Zahlung_fuer_Besiegelung ;
    skos:definition "Zahlung für Urkundensiegel bezeichnet den Zahlungsanlass der Gebühr für die offizielle Beglaubigung einer Urkunde durch ein Siegel."@de ;
    skos:example "RG V 08164: Rodolphus (Rudolphus, Radulphus, Ro(e)dulphus, Robertus) de Diepholt ep. Traiect. can. eccl. Colon. preficitur eccl. Traiect. vac. p. transl. Swederi <de Culembergh> ad aepisc. Caesarien. 10. decb. 32 L 316 109vss, Acta Misc. 1 238rss, Arm. XII 121 A 141rs, ( c. solitis litt. ) 23. ian. 33 Florenz, Magl. Classe XXXI, 63 23v, oblig. p. Rasonem Dogert can. eccl. Traiect. (Thoma Leonardi de Spinel(l)is de Florentia factore Francisci Althiblanchi(i) de Albertis et sociorum fideiussore) 8. iul. 33 OS 64 174rs, OS 70 87vs, solv. 1000 fl. pro commun. <et min.> serv. p.m. Francisci Althiblanchi de Albertis <Thome de Spinellis> 8. iul. 33 IE 394 50r, IE 395 5r, IE 396 4r, 9. iul. 33 OS 63 246v, Q 1118 111v, 10. iul. 33 OS 65 188v, solv. 800 fl. <pro commun. serv.> p.m. Thome Leonardi de Spinellis de Florentia factoris Francisci Althiblanchi de Albertis <Francisci d’Alberti> R. cur. merc. sequentis 4. nov. 33 Q 1118 127v, IE 392 17v, IE 392A 24r, solv. 500 fl. pro residuo commun. [serv.] <p.m. Thome Leonardi de Spinellis de Florentia factoris> p.m. Francisci de Albertis 5. nov. 33 IE 394 58v, IE 395 14r, IE 396 13r, Q 1118 128r, solv. 1300 fl. pro commun. serv. et 287 fl. 25 sol. pro min. serv. p.m. Francisci Althiblanchi merc. Florentin. 9. nov. 33 OS 74 28v, solv. 1587 fl. 25 sol. 11. nov. 33 OS 65 196r, solv. 3 fl. pro sigillo quitantie 7. nov. 33 SM 2 68r, solv. 287 fl. 25 sol. pro min. serv. 16. nov. 33 SM 2 8v, solv. 115 fl. pro sacris 16. nov. 33 SM 2 35v, solv. 73 fl. 33 sol. 4 den. pro subdiacon. 16. nov. 33 SM 2 138r, solv. 2 fl. pro sigillo litt. ian. 1434 SM 2 68v."@la .

:Zahlung_fuer_Weihe a owl:Class ;
    rdfs:label "Zahlung für Weihe"@de ;
    :stringInRGX "solv. pro subdiacon."@la ;
    rdfs:subClassOf :Person_zahlt_Geld_an_Kammer ;
    skos:definition "Zahlung für Weihe bezeichnet den Zahlungsanlass, bei dem im Zusammenhang mit der Spendung einer kirchlichen Weihe eine Zahlung geleistet wird."@de ;
    skos:example "Balduinus de Wenden prior mon. s. Michaelis Lunenborg. o. s. Ben. Verden. dioc. presb. decr. doct. solv. pro subdiacon. 10 fl. mart. 1419 SM 1 119r. (RG IV 00778)"@la .

:Zahlung_fuer_Zehnt a owl:Class ;
    rdfs:label "Zahlung für Zehnt"@de ;
    :stringInRG "solv. pro decimis"@la ;
    rdfs:subClassOf :Person_zahlt_Geld_an_Kammer ;
    skos:definition "Zahlung für Zehnt bezeichnet den Zahlungsanlass der Entrichtung des kirchlichen Zehnten."@de ;
    skos:example "Alexander (de Massouia) solv. pro decimis 40 fl. p. Gotfridum Friling can. Trident. 19 iul. 1430 Q 6 23r.(RG IV 00288)"@la .

:Zensuszahlung_aufgrund_von_Exemtion a owl:Class ;
    rdfs:label "Zensuszahlung aufgrund von Exemtion"@de ;
    :stringInRG "solv. pro censu"@la ;
    rdfs:subClassOf :Person_zahlt_Geld_an_Kammer ;
    skos:definition "Zensuszahlung aufgrund von Exemtion bezeichnet den Zahlungsanlass, bei dem aufgrund einer gewährten Exemtion ein regelmäßiger Zensus an die päpstliche Kammer entrichtet wird."@de ;
    skos:editorialNote "Vgl. RG Bearbeitungshinweise, S. 74-75 (zum Fondo Camerale)."@de ;
    skos:example "Gaspar abb. et conv. mon. Kempinen. o. s. Ben. Misnen. dioc.: solv. pro censu 9 an. ratione exemptionis d. mon. 9 fl. adc. p. manus Melchioris de Meckau can. Brixin. 7.iul.80 FC 1130 70v"@la .

:Zisterzienser a owl:Class ;
    rdfs:label "Zisterzienser"@de ;
    :stringInRG "o. Cist."@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Zisterzienser sind ein religiöser Orden. \"Der Zisterzienserorden entstand aus der Tradition des Benediktinerordens und geht auf das Jahr 1098 zurück, als sich der Abt Robert von Molesme mit 21 Mönchen in Cîteaux niederließ, um hier sein Reformprogramm zu verwirklichen: Die Benediktregel sollte in ihrer ganzen \"Reinheit\" gelebt werden. Rückbesinnung auf die Anfänge des Mönchtums, Armut, Handarbeit, Einfachheit und Weltabgeschiedenheit galten als Ideal. 1113 trat Bernhard von Clairveaux dem Orden bei, der ihm zu großem Aufschwung verhalf und die Spiritualität der Zisterzienser prägte. 1119 wurden sowohl Cîteaux als Mutterkloster als auch die Charta Caritas bestätigt.\" (https://database.factgrid.de/wiki/Item:Q142148)"@de .

:advocatus_consistorii_et_camere_apostolice a owl:Class ;
    rdfs:label "advocatus consistorii et camere apostolice"@de ;
    :stringInRG "consist. advoc. cam."@la ;
    :stringInRGX "consistorii et fisci ap. advocatum"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein advocatus consistorii et camere apostolice ist ein Bediensteter der apostolischen Kammer. Vgl. RG 3, S. 29*."@de ;
    skos:example "RG IV 09175: Johannes Scrimp cler. Monast. de conf. can. et preb. eccl. s. Johannis Traiect. vac. p. o. Arnoldi Bruen vel res. Justini de Planta consist. advoc. cam. cler. et script., n. o. can. et preb. eccl. b. Marie Reyssen. Colon. dioc. 25 oct. 1418 S 117 81."@la,
        "RG VIII 04563: Nicolaustit. s. Petri ad vincula presb. card. et ep. Brixin. qui p. Sigismundum Austrie ducem in castro Bruneck sue dioc. obsessus fuerat ad extorquendum castrum Taufers necnon pec. summam et plures litt. (quod instigante Michaele de Prato causarum cur. cam. ap. procur. in consistorio gener. p. Andream de Sancta Cruce utr. iur. doct. d. consistorii et fisci ap. advocatum exposita est, Johanni tit. s. Prisce presb. card. ac Johanni Atrebaten. et Dominico Torcellen. ep. causa commissa): assign. term. 1. aug. 60 ad decl. penas contra d. ducem 19. mai. 1460 V 476 236v-239r, Arm. 31.58 113r-117r."@la .

:an_der_Kurie_anwesend a :Anwesenheitsstatus,
        owl:NamedIndividual ;
    rdfs:label "an der Kurie anwesend"@de ;
    :stringInRG "pres. in cur."@la,
        "presens in cur."@la,
        "presens in curia"@la ;
    :stringInRGX "in curia personaliter existens"@la ;
    skos:definition "Die Person war persönlich an der Kurie anwesend. Um den Ort genau zu bestimmen, braucht man das Datum des Regests und den betreffenden Papst."@de .

:autorisiert_die_Ausstellung_von a owl:ObjectProperty ;
    rdfs:label "autorisiert die Ausstellung von"@de,
        "authorizes the issuance of"@en ;
    rdfs:domain :Gnadenerweis ;
    rdfs:range :Paepstliche_Littera ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz eines Gnadenerweises und der Instanz einer päpstlichen Littera her, deren Ausstellung durch diesen Gnadenerweis autorisiert wird."@de .

:besetzt a :Pfruendenstatus_Besetzung,
        owl:NamedIndividual ;
    rdfs:label "besetzt"@de ;
    :stringInRGX "obtinet"@la,
        "possidet"@la ;
    skos:definition "Der Status besetzt bedeutet, dass eine Pfründe sicher einen aktuellen Inhaber hat."@de ;
    skos:editorialNote "Besetzt ist der Status einer Pfründe, die mit der Formel quos ... obtinet; possidet; non-Obstanzformeln etc. beschrieben wird."@de ;
    skos:example "RG 5/192: \"rect. par. eccl. de Joyeo Meten. dioc. (quam possidet)"@la,
        "RG IV 03131: Fredericus Rese iun. cler. Trever. de custod. in eccl. colleg. ss. Martini et Arbogasti in Surburg Argent. dioc. ac scolastr. in eccl. s. Walpurgis in Wilburg Trever. dioc. quos Fredericus Rese sen. sine disp. obtinet 12 ian. 1426 S 195 233v."@la .

:bezieht_sich_auf_Amt a owl:ObjectProperty ;
    rdfs:label "bezieht sich auf Amt"@de ;
    rdfs:domain :Pfruende ;
    rdfs:range :Amt ;
    rdfs:subPropertyOf :bezieht_sich_auf ;
    skos:definition "Diese Property weist einer Instanz von Pfründe ein Amt zu."@de .

:bezieht_sich_auf_Pfruende a owl:ObjectProperty ;
    rdfs:label "bezieht sich auf Pfründe"@de ;
    rdfs:domain :Ereignis ;
    rdfs:range :Pfruende ;
    rdfs:subPropertyOf :bezieht_sich_auf ;
    skos:definition "Diese Property verbindet ein Ereingnis (Pfründenvergabe, Gerichtsprozess, Annatenzahlung etc.) mit einer Instanz von Pfründe."@de .

:bezieht_sich_auf_RG-Band a owl:AnnotationProperty ;
    rdfs:label "bezieht sich auf RG-Band"@de ;
    rdfs:domain :Fundstelle ;
    rdfs:range xsd:string ;
    skos:editorialNote "Diese Annotation Property dient dazu kenntlich zu machen, in welchen RG-Bänden eine bestimmte Kuriale Überlieferungseinheit überhaupt erwähnt wird."@de .

:bezieht_sich_auf_kirchliche_Institution a owl:ObjectProperty ;
    rdfs:label "bezieht sich auf kirchliche Institution"@de ;
    rdfs:domain :Pfruende ;
    rdfs:range :Kirchliche_Institution ;
    rdfs:subPropertyOf :bezieht_sich_auf ;
    skos:definition "Diese Property weist einer Instanz von Pfründe die zu ihr gehörige kirchliche Institution zu."@de .

:clericus a :Weihegrad,
        owl:NamedIndividual ;
    rdfs:label "clericus"@de ;
    skos:definition "Ein clericus ist im Kontext der Weihen eine Person mit klerikalem Status, der durch Tonsur oder einen nicht näher bestimmten Weihegrad begründet sein kann. Clericus ist kontextabhängig zu verstehen: Der Begriff kann im Weihekontext eine nicht näher bestimmte Weihestufe bzw. Tonsur bezeichnen, aber auch allgemein den kirchlichen Stand eines Klerikers im Unterschied zu einem Laien."@de ;
    skos:editorialNote "Kombinationen aus Kleriker- oder Weihegradangabe und Diözese, z. B. cler. Colon. dioc., acol. Colon. dioc., subdiac. Colon. dioc., diac. Colon. dioc. oder presb. Colon. dioc., bezeichnen im RG-Kontext die Inkardination, also die Diözese, in der der Kleriker den genannten Grad empfangen hat; sie bezeichnen nicht notwendig seinen aktuellen Aufenthalts-, Amts- oder Wirkungsort."@de .

:declaratio_litteras_perinde_valere a owl:Class ;
    rdfs:label "declaratio litteras perinde valere"@de ;
    :stringInRG "perinde val."@la,
        "perinde valere"@la ;
    rdfs:subClassOf :Nachbesserung ;
    skos:definition "Declaratio litteras perinde valere ist die Erklärung, dass eine früher ausgestellte Bulle trotz Formfehlern oder nachträglich eingetretener Änderungen weiterhin dieselbe Rechtskraft haben soll. Das Formular kommt im RG meist im Zusammenhang mit Expektanzen vor. Vgl. Bearbeitungshinweise, S. 54."@de ;
    skos:example "RG V 00015: Adam de Papenhoven cler. Leod. dioc., qui vig. prov. Juliani [de Cesarinis] card. s. Angeli legati par. eccl. de Achel quarta capel. nunc. Leod. dioc. (20 m. arg. ) vac. p.o. Gob(b)elini de Papenhoven assec. est can. eccl. s. Pauli Leod., sigillifer Johannis [de Heinsberg] ep. Leod.: motu pr. de perinde valere gr. expect. s.d. 11. mart. 37 ad can. c. reserv. preb. etc. eccl. s. Servatii Traiect. Leod. dioc. et ad benef. ad coll. ep. Leod. ac si tunc sigillifer d. ep. fuisset 4. iun. 1440 S 371 245rs."@la .

:depositarius a owl:Class ;
    rdfs:label "depositarius"@de ;
    :stringInRGX "depositarius"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein depositarius pape ist ein von der Apostolischen Kammer bestellter Bankier, über den päpstliche Geldgeschäfte abgewickelt wurden. Ihm wurden eingehende Kammergelder zugeleitet; zugleich war er verpflichtet, bei erschöpftem päpstlichem Konto Geld vorzuschießen. Die Bestellung erfolgte ad beneplacitum pape und konnte häufig wechseln. Vgl. RG 3, S. 31*."@la ;
    skos:example "Gaspar de Ricasolis minutorum et iurium officialium pape depositarius recip. 163 duc. auri in adc. a papa persolvendos ex eo quod bulle prov. de eccl. Agrien. transmisse sunt ad L[aurentium] ep. Ferrarien. in partibus Alemanie et contra Bohemos hereticos oratorem 3. mart. 1469 FC I 1235 91v ."@la .

:dilectus a owl:Class ;
    rdfs:label "dilectus"@de ;
    :stringInRGX "dilectus"@la ;
    rdfs:subClassOf :Funktion ;
    skos:definition "Dilectus ist eine ehrende Bezeichnung für eine Person, die entweder als Selbstbezeichnung oder als Bekundung durch eine andere Person verwendet wird und ein Verhältnis von Wertschätzung, Nähe oder besonderer Zugewandtheit ausdrückt."@de ;
    skos:example "RG III 00313: Baldemarus Johannis Byebelnheymer (Biebelnheim) presb., dilectus Landulphi diac. card. s. Nicolai in Carcere Tuliano, can. mon. s. Antonii o. s. Aug. Viennen. dioc. […]"@la .

:erworben_im_Fach a owl:ObjectProperty ;
    rdfs:label "erworben im Fach"@de,
        "obtained in subject"@en ;
    rdfs:domain :Akademischer_Grad ;
    rdfs:range :Studienfach ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einem akademischen Grad ein Studienfach zu und dient der Spezifikation des fachlichen Bereichs, in dem der akademische Grad erworben wurde."@de .

:exempt a owl:NamedIndividual ;
    rdfs:label "exempt"@de ;
    :stringInRG "R.E. immed. subiect."@la,
        "Rom. eccl. immed. subiect."@la,
        "Romane cur. immed. subiecti"@la,
        "ap. sed. immed. subiect."@la ;
    :stringInRGX "exempti"@la ;
    skos:definition "Direkte Unterstellung eines Bistums oder einer kirchlichen Institution unter den Papst. \"Durch Exemtionsprivilegien wurden Kirchen von der Gewalt ihrer Obern befreit, Klöster, Kollegiatskirchen und Pfarreien von der des Bischofs und seiner Gehilfen, Kapellen von der des übergeordneten Pfarrers. Dadurch wurde natürlich die regelmäßige Verwaltung der Diözese gestört.\" (RG 2, S. 39)."@de ;
    skos:example "RG VII 00177: Arnoldus de Hornert decr. doct. ex utr. par. de mil. gen. monach. mon. Egmonden. o. s. Ben. Traiect. dioc. sedi ap. immed. subiecti de conf. ann. pens. 12 nobilium aureorum monete regis Anglie sibi a Wilhelmo abb. assign. 18 apr. 1458 S 508 239rss."@la,
        "RG VII 00431: Corbien. Abb. etc. exempti mon. o. s. Ben. Paderburn. dioc. : de conserv., fiat ad 20 an. 28 apr. 1457 S 501 78vs."@la .

:findet_statt a owl:ObjectProperty ;
    rdfs:label "findet statt"@de ;
    rdfs:domain :Ereignis ;
    rdfs:range :Ort ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Ein Ereignis wird dem Ort zugeordnet, an dem es stattfand."@en ;
    skos:editorialNote "http://www.cidoc-crm.org/cidoc-crm/P7_took_place_at"@en .

:findet_statt_im_institutionellen_Kontext_von a owl:ObjectProperty ;
    rdfs:label "findet statt im institutionellen Kontext von"@de ;
    rdfs:domain :Ereignis ;
    rdfs:range :Paepstliche_Kurie ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "In manchen Fällen wird im Kontext eines Weihempfangs oder eines Todesfalles kein Ort genannt, sondern es wird gesagt: in curia o.Ä."@de ;
    skos:editorialNote "Die Ortsidentifizierung kann nur mithilfe externer Quellen, wie einem Itinerar stattfinden."@de .

:geboren_in a owl:ObjectProperty ;
    rdfs:label "geboren in"@de ;
    rdfs:domain :Person ;
    rdfs:range :Ort ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Gibt den Geburtsort einer Person an."@de .

:gegenwaertig_vakant a :Pfruendenstatus_Besetzung,
        owl:NamedIndividual ;
    rdfs:label "gegenwärtig vakant"@de ;
    :stringInRG "vac."@la ;
    skos:definition "Der aktuelle Vakanzstatus einer Pfründe (vac.): Vakant ist der Status einer Pfründe, die mit der Abkürzung vac. (für vacans) beschrieben wird. Der vakante Status vac. wird durch Vakanzgründe näher bestimmt (s. Klasse Vakanzgrund)."@de ;
    skos:example "RG III 00003: Albertns el. Ratisbon. prov. post elect. capit. super eccl. Ratisbon. vac. per ob. Johannis 24 iul. 1409 C 1 4, Ind. 323 127."@la .

:gratis_pro_medietate a owl:Class ;
    rdfs:label "gratis pro medietate"@de ;
    :stringInRG "gratis pro medietate"@la ;
    rdfs:subClassOf :gratis ;
    skos:definition "Gratis pro medietate bezeichnet den teilweisen Erlass der Expeditionskosten einer päpstlichen Urkunde, bei dem dem Petenten die Hälfte der Ausstellungskosten erlassen wird."@de ;
    skos:example "RG VIII 00003 - Achacius Aspaher cler. Patav. dioc. prov. de 2 benef. ad coll. ep. etc. Ratisbon. necnon prep. etc. mon. s. Nicolai e. m. Patav. o. s. Aug. , gratis pro medietate 26. nov. 1458 V 500 1rs."@la .

:hat_Ablassart a owl:ObjectProperty ;
    rdfs:label "hat Ablassart"@de ;
    rdfs:domain :Ablass ;
    rdfs:range :Ablassart ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Qualifiziert einen Ablass als vollständigen (=Plenar-) Ablass oder als eingeschränkten Teilablass."@de .

:hat_Ablassempfaenger a owl:ObjectProperty ;
    rdfs:label "hat Ablassempfänger"@de,
        "had indulgence recipient"@en ;
    ns1:inverseOf "nimmt teil als Ablassempfänger"@de ;
    rdfs:domain :Ablass ;
    rdfs:range :Institution ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz der Activity Gnadenerweis vom Typ Ablass mit der Institution, der der Ablass gewährt wurde."@de .

:hat_Alter a owl:DatatypeProperty ;
    rdfs:label "hat Alter"@de,
        "has age"@en ;
    rdfs:domain :Person ;
    rdfs:range xsd:integer ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Person einen Zahlenwert zu, der das Alter der Person angibt."@de ;
    skos:editorialNote "In manchen Fällen gibt der Petent sein Alter explizit an, weil es für den Fall relevant ist (siehe Beispiel). In anderen Fällen lässt sich das Alter aus kirchenrechtlichen Bestimmungen erschließen (z.B. Dispens wg. Altersdefekt)."@de ;
    skos:example "hier in Klammern (23): RG IV 00041: Adolphus de Eppensteyn (Appensteyn, Eppesteyn) can. Colon. de com. gen. de disp. sup. def. et. (23) 17 sept. 1427 S 211 26v."@la .

:hat_Amt a owl:ObjectProperty ;
    rdfs:label "hat Amt"@de,
        "holds office"@en ;
    rdfs:domain :Person ;
    rdfs:range :Amt ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einer Person ein Amt zu und ist zu verwenden, wenn nicht eindeutig bestimmbar ist, ob es sich um ein kirchliches oder ein weltliches Amt handelt."@de .

:hat_Anwesenheitsstatus a owl:ObjectProperty ;
    rdfs:label "hat Anwesenheitsstatus"@de ;
    rdfs:domain :Person ;
    rdfs:range :Anwesenheitsstatus ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Erlaubt die Aussage, dass eine Person persönlich an der Kurie anwesend war."@de .

:hat_Bandnummer a owl:DatatypeProperty ;
    rdfs:label "hat Bandnummer"@de,
        "has volume number"@en ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Datenwert, der die ordinale Kennzeichnung eines Bandes innerhalb einer zusammengehörigen Folge von Bänden angibt, einschließlich Bänden von Publikationen, Editionen und Registerquellen."@de .

:hat_Beruf a owl:ObjectProperty ;
    rdfs:label "hat Beruf"@de,
        "has occupation"@en ;
    rdfs:domain :Person ;
    rdfs:range :Beruf ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einer Person einen Beruf zu."@de .

:hat_Betrag a owl:DatatypeProperty ;
    rdfs:label "hat Betrag"@de,
        "has amount"@en ;
    rdfs:domain :Geldsumme ;
    rdfs:range xsd:integer ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einem monetären Betrag einen Zahlenwert zu und dient der Angabe der Höhe des Geldbetrags. \"Diese Property ermöglicht es, eine Instanz von E54 Dimension durch eine Instanz des primitiven Typs E60 Number zu approximieren.\" \"This property allows an instance of E54 Dimension to be approximated by an instance of E60 Number primitive.\" (CIDOC)"@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/P90_has_value> .

:hat_Bullenverleser a owl:ObjectProperty ;
    rdfs:label "hat Bullenverleser"@de ;
    rdfs:domain :Korrektur-_Lesung_einer_Bulle ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Eine Person, die eine Bulle verliest: l.b. (lectio bulle) - Person nie bekannt."@de .

:hat_Datum a owl:DatatypeProperty ;
    rdfs:label "hat Datum"@de,
        "has date"@en ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:date ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Klasseninstanz ein Datum zu und dient der Angabe eines zeitlichen Bezugspunkts."@de ;
    skos:editorialNote """1. Zur Anbindung eines Fundstellendatums an den dazugehörigen Quellenbeleg. Das Fundstellendatum bezieht sich primär auf das zentrale Ereignis, während es für nachgeordnete Ereignisse nur als terminus ante quem zur Datierung herangezogen werden kann.
2. Zur Anbindung von In-Text-Daten direkt an den dazugehörigen Textteil, z.B. ein Event von Typ "nachgeordnetes Event"."""@de .

:hat_Dauervermerk a owl:DatatypeProperty ;
    rdfs:label "hat Dauervermerk"@de,
        "has duration note"@en ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:editorialNote "Diese Data Property ordnet einer Instanz von Activity eine nicht-quantifizierte Dauerangabe als Text zu und dient der Erfassung freier oder formelhafter Dauerbezeichnungen (z.B ad vitam)."@de ;
    skos:example "\"ad vitam\": RG 3/235: Amplonius de Berka mag. in med. et art. et ad legendum phisicam in univ. studii Colon. per commun. civit. Colon. deput. disp. super lectura phisice etc. ad vitam l mart. 1414 L 172 240."@la .

:hat_Delegierten_Richter a owl:ObjectProperty ;
    rdfs:label "hat Delegierten Richter"@de,
        "had delegated judge"@en ;
    ns1:inverseOf "nimmt teil an als Delegierter Richter"@de ;
    :stringInRG "iudex delegatus"@la ;
    rdfs:domain :Gerichtsprozess ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Prozessvorsteher ;
    skos:definition "Diese Property verbindet eine Instanz der Activity Gerichtsprozess mit einer Person, die von einer Institution oder einer anderen, höher stehenden Person mit der temporären Amtsgewalt eines Richters ausgestattet wurde, wobei diese Amtsgewalt zeitlich, lokal oder fallspezifisch beschränkt sein kann."@de ;
    skos:example "RG V 05061: […] [Johannes Schele] ep. Lubic., iudex delegatus in lite abb. etc. mon. Montismaioris o. s. Ben. Arelaten. dioc. contra abb. etc. o. s. Aug. mon. s. Antonii Viennen. dioc. […]"@la .

:hat_Dioezesanzugehoerigkeit a owl:ObjectProperty ;
    rdfs:label "hat Diözesanzugehörigkeit"@de ;
    rdfs:domain owl:Thing ;
    rdfs:range :Dioezese ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Die Property weist einer Instanz der Ontologie eine Diözese zu."@de ;
    skos:editorialNote "Wenn ein Kleriker mit einer Diözese genannt wird, dann wird dies als Inkardination bezeichnet (cler./acol./subdiac./diac./presb. + Diözese)."@de .

:hat_Ehepartner a owl:ObjectProperty ;
    rdfs:label "hat Ehepartner"@de,
        "has spouse"@en ;
    ns1:inverseOf "ist Ehepartner von"@de ;
    rdfs:domain :Person ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Familienbeziehung_zu ;
    skos:definition "Diese Property stellt eine eheliche Beziehung zwischen zwei Instanzen der Klasse Person her und gibt an, dass die eine Person Ehepartner der anderen Person ist."@de .

:hat_Entsandten a owl:ObjectProperty ;
    rdfs:label "hat Entsandten"@de,
        "had envoy"@en ;
    ns1:inverseOf "nimmt teil an als Entsandter"@de ;
    rdfs:domain :Entsendung ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz der Activity Entsendung mit der Person, die entsandt wurde."@de .

:hat_Entsender a owl:ObjectProperty ;
    rdfs:label "hat Entsender"@de ;
    rdfs:domain :Entsendung ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Eine Instanz von E39 Actor, die eine Person irgendwohin entsendet."@de .

:hat_Expeditionsmodalitaet a owl:ObjectProperty ;
    rdfs:label "hat Expeditionsmodalität"@de,
        "has expedition modality"@en ;
    rdfs:domain :Gnadenerweis ;
    rdfs:range :Expeditionsmodalitaet ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz eines Gnadenerweises und der Instanz einer Expeditionsmodalität her, nach der die Ausstellung der zugehörigen Urkunde erfolgt."@de ;
    skos:editorialNote "Es ist sinnvoll die Expeditionsmodalität an das Event Gnadenerweis zu modellieren, da sie, wie die Gnade selbst, erbeten und gewährt werden musste. Eine Modellierung an die physische Manifestation des Gnadenerweises, der päpstlichen Littera, verbietet sich daher."@de .

:hat_FactGrid-ID a owl:DatatypeProperty ;
    rdfs:label "hat FactGrid-ID"@de ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz der Ontologie eine FactGrid-ID als Zeichenkette zu."@de .

:hat_Familienname a owl:ObjectProperty ;
    rdfs:label "hat Familienname"@de,
        "has family name"@en ;
    rdfs:domain :Person ;
    rdfs:range :Familienname ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse Person und einer Instanz von Familienname her."@la ;
    skos:example "Bodecker (RG VI 01496)"@la .

:hat_Familiennamensvariante a owl:ObjectProperty ;
    rdfs:label "hat Familiennamensvariante"@de ;
    rdfs:domain :Person ;
    rdfs:range :Familienname ;
    rdfs:subPropertyOf owl:topObjectProperty .

:hat_Familienstand a owl:ObjectProperty ;
    rdfs:label "hat Familienstand"@de,
        "marital status"@en ;
    rdfs:domain :Person ;
    rdfs:range :Familienstand ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt eine Beziehung zwischen einer Instanz der Klasse Person und einer Instanz der Klasse Familienstand her und gibt an, ob die Person ledig, verheiratet oder der Familienstand unbekannt ist."@de .

:hat_Folioangabe a owl:DatatypeProperty ;
    rdfs:label "hat Folioangabe"@de,
        "has folio number"@en ;
    rdfs:domain :Fundstelle ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:editorialNote "Diese Data Property ordnet einer Instanz von Fundstelle eine Folio-Nummer als Zeichenkette zu"@de ;
    skos:example "1r"^^xsd:string .

:hat_Fuersprecher a owl:ObjectProperty ;
    rdfs:label "hat Fürsprecher"@de,
        "had intercessor"@en ;
    ns1:inverseOf "nimmt teil an als Fürsprecher"@de ;
    :stringInRG "supplic."@la,
        "supplicante"@la ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Aktivität mit der Person, die für einen Petenten Fürsprache an der Kurie einlegt, wobei der Fürsprecher nicht selbst an der Kurie anwesend sein muss und es sich in der Regel um eine prominente Person handelt."@de ;
    skos:example "Albertus Holteker cler. Magunt. de (Johanne de Feys datario pro fam. supplic. ) benef. Avinion. 21 apr. 1420 S 141 121v."@la,
        "RG IX 00026: Admont Abb. et conv. mon. A. o.s. Ben. Salzeburg. dioc. : supplic. Friderico R.I. de indulg. 5 an. pro par. eccl. b. Marie Cholben Salzeburg. dioc. d. mon. incorp."@la .

:hat_Fundstelle a owl:ObjectProperty ;
    rdfs:label "hat Fundstelle"@de,
        "has source"@en ;
    rdfs:domain :Quellenbeleg ;
    rdfs:range :Fundstelle ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Angabe der Archivalien und Handschriften, aus denen das Regest im RG erstellt worden ist (Datum und Registerserie)."@de .

:hat_Funktion a owl:ObjectProperty ;
    rdfs:label "hat Funktion"@de,
        "has role"@en ;
    rdfs:domain :Person ;
    rdfs:range :Funktion ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse Person und einer Instanz der Klasse Funktion her."@de .

:hat_GND-ID a owl:DatatypeProperty ;
    rdfs:label "hat GND-ID"@de ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz der Ontologie eine GND-ID als Zeichenkette zu."@de .

:hat_GSN-ID a owl:DatatypeProperty ;
    rdfs:label "hat GSN-ID"@de ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz der Ontologie eine GSN-ID als Zeichenkette zu."@de .

:hat_Geldsumme a owl:ObjectProperty ;
    rdfs:label "hat Geldsumme"@de,
        "has sum of money"@en ;
    rdfs:domain :Geldzahlung ;
    rdfs:range :Geldsumme ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ermöglicht es, eine Instanz der Klasse Geldzahlung mit einer bestimmten Geldsumme (z.B. 30 fl.), die gezahlt wurde, zu verknüpfen."@en .

:hat_Geonames-ID a owl:DatatypeProperty ;
    rdfs:label "hat Geonames-ID"@de ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz der Ontologie eine Geonames-ID als Zeichenkette zu."@de .

:hat_Geschlecht a owl:ObjectProperty ;
    rdfs:label "hat Geschlecht"@de ;
    rdfs:domain :Person ;
    rdfs:range :Geschlecht ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Die Property weist einer Person ein Geschlecht zu."@de ;
    skos:editorialNote "Geschlecht bezeichnet im Kontext des Repertorium Germanicum eine personenbezogene Zuschreibung, die – sofern nicht ausdrücklich genannt – aus dem Vornamen und aus grammatischen Merkmalen der Quelle (z. B. Pronomen) erschlossen wird."@de .

:hat_Geschwister a owl:ObjectProperty ;
    rdfs:label "hat Geschwister"@de,
        "has sibling"@en ;
    ns1:inverseOf "ist Geschwisterteil von"@de ;
    rdfs:domain :Person ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Familienbeziehung_zu ;
    skos:definition "Diese Property stellt eine familiäre Beziehung zwischen zwei Instanzen der Klasse Person her und gibt an, dass die beteiligten Personen Geschwister sind."@de .

:hat_Gnadengewaehrer a owl:ObjectProperty ;
    rdfs:label "hat Gnadengewährer"@de ;
    rdfs:domain :Gnadenerweis ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Rolle des Papstes in der Aktivität Gnadenerweis"@de .

:hat_Kind a owl:ObjectProperty ;
    rdfs:label "hat Kind"@de ;
    ns1:inverseOf "hat Mutter"@de,
        "hat Vater"@de ;
    rdfs:domain :Person ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Familienbeziehung_zu ;
    skos:definition "Diese Property stellt die Beziehung zwischen zwei Instanzen der Klasse Person her, wobei die eine Person als Kind der anderen Person bezeichnet wird."@de .

:hat_KlosterID-GS-ID a owl:DatatypeProperty ;
    rdfs:label "hat KlosterID-GS-ID"@de ;
    rdfs:domain :Religioese_Gemeinschaft ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz von Religiöse Gemeinschaft eine KlosterID-GS-ID als Zeichenkette zu."@de .

:hat_Kommissionsempfaenger a owl:ObjectProperty ;
    rdfs:label "hat Kommissionsempfänger"@de,
        "had commission recipient"@en ;
    ns1:inverseOf "nimmt teil an als Kommissionsempfänger"@de ;
    rdfs:domain :Kommissionsvermerk ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:editorialNote "Diese Property verbindet einen Kommissionsvermerk mit der Person, die in dem Vermerk als committ. genannt wird."@de ;
    skos:example "RG V 00061: Agnes de Bronchorst (Brouchorst) de illustri gen., can. sec. eccl. [s. Viti] Altinen. (de Elten) Traiect. dioc., in 22 an. sue et. constit., in abbam. d. eccl. el. de disp. sup. def. et. ( committ. mag. Petro de Mera prep. eccl. Embricen. [Traiect. dioc.]) 17. apr. 1443 S 391 146v."@la .

:hat_Kommissionsvermerk a owl:ObjectProperty ;
    rdfs:label "hat Kommissionsvermerk"@de,
        "has commission note"@en ;
    rdfs:range :Kommissionsvermerk ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Die Property verbindet eine Instanz von Activity (E7) mit einem Kommissionsvermerk."@de .

:hat_Microfilmangabe a owl:DatatypeProperty ;
    rdfs:label "hat Microfilmangabe"@de,
        "has microfilm reference"@en ;
    :stringInRG "microf. p. 311."@de ;
    rdfs:domain :Fundstelle ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz von Fundstelle eine Microfilmangabe als Zeichenkette zu. Microfilmangaben kommen nur in seltenen Fällen anstelle von Band- und Folioangaben vor (insbesondere in den Bänden 5, 6 und 9)."@de ;
    skos:example "RG 5/1: […] 7. apr. 1445 Paris, Q. A. 1 microf. p. 311."@de .

:hat_Mutter a owl:ObjectProperty ;
    rdfs:label "hat Mutter"@de,
        "has mother"@en ;
    ns1:inverseOf "hat Kind"@de ;
    rdfs:domain :Person ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Familienbeziehung_zu ;
    skos:definition "Diese Property stellt die Beziehung zwischen zwei Instanzen der Klasse Person her, wobei die eine Person als Mutter der anderen Person bezeichnet wird."@de .

:hat_Name a owl:DatatypeProperty ;
    rdfs:label "hat Name"@de,
        "has name"@en ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse Person und einer Zeichenkette her, die den Vollnamen der Person oder eines Ortes repräsentiert."@de ;
    skos:example "Johannes Bodecker de Castronovo (RG VI 01496)"@la .

:hat_Namenszusatz a owl:DatatypeProperty ;
    rdfs:label "hat Namenszusatz"@de,
        "has name suffix"@en ;
    rdfs:domain :Person ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse Person und einer Instanz der Klasse Name her, die einen Namenszusatz der Person bezeichnet, etwa einen Herkunfts-, Adels- oder Ortszusatz."@de ;
    skos:example "de Castronovo (RG VI 01496)"@la .

:hat_ORCID-ID a owl:DatatypeProperty ;
    rdfs:label "hat ORCID-ID"@de ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz der Ontologie eine ORCID-ID als Zeichenkette zu."@de .

:hat_Obligationsbeauftragten a owl:ObjectProperty ;
    rdfs:label "hat Obligationsbeauftragten"@de,
        "had obligation proxy"@en ;
    ns1:inverseOf "nimmt teil an als Obligationsbeauftragter"@de ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz von Activity mit der Person, die stellvertretend für eine andere Person die Zahlungsverpflichtung für den Empfang einer Pfründe an der Kurie abgibt, in den Quellen in der Regel eingeleitet durch oblig. p. m.."@de ;
    skos:example "RG 5/40: o.s.a (obligatio super annata) per Johannem Scade procuratorem causarum in Romana curia"@la,
        "RG II 00012: Anselmus abb. mon. s. Petri Novellarien [o. s. Ben.] Argent. dioc. oblig. p. m. Johannis Kesseler dec. eccl. s. Jacobi Bamberg. et recogn. oblig. pro Johanne predec. 23 iul. 1388 O 48 106v."@la .

:hat_Ordenszugehoerigkeit a owl:ObjectProperty ;
    rdfs:label "hat Ordenszugehörigkeit"@de,
        "has religious order affiliation"@en ;
    rdfs:domain :Akteur ;
    rdfs:range :Orden ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property weist einer Instanz von Akteur eine Ordenszugehörigkeit zu."@de .

:hat_Ort a owl:ObjectProperty ;
    rdfs:label "hat Ort"@de ;
    rdfs:domain :Akteur ;
    rdfs:range :Ort ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Die Property weist einer Person oder einer Institution einen Ort zu, ohne dabei zu spezifizieren, was damit konkret gemeint ist."@de .

:hat_Patrozinium a owl:ObjectProperty ;
    rdfs:label "hat Patrozinium"@de,
        "has patrocinium"@en ;
    rdfs:domain :Institution ;
    rdfs:range :Patrozinium ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz einer Institution und einer Instanz eines Patroziniums her, dem die Institution geweiht ist."@de .

:hat_Permutationszeugen a owl:ObjectProperty ;
    rdfs:label "hat Permutationszeugen"@de ;
    rdfs:domain :Pfruendentausch ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Ermöglicht die Anbindung derjenigen Person an ein Ereignis Pfründentausch, vor der der Tausch vollzogen wurde."@de ;
    skos:editorialNote "Der Zeuge der Permutation wird i.d.R. nach der Präposition coram im Ablativ angegeben."@de ;
    skos:example "RG 2/767: […] perm. causa inter ipsum et Hermannum de Wallen fact. coram Johanne Clunsevoet can. Monast. hab. pot. ab Ottone ep. Monast. pro can. et preb. Monast. […]"@la .

:hat_Personenzuschreibung a owl:ObjectProperty ;
    rdfs:label "hat Personenzuschreibung"@de,
        "has personal attribution"@en ;
    rdfs:domain :Person ;
    rdfs:range :Personenzuschreibung ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse Person und einer Personenzuschreibung her, die nicht dem sozialen Stand oder einem Amt zuzuordnen ist."@de .

:hat_Petenten a owl:ObjectProperty ;
    rdfs:label "hat Petenten"@de,
        "had petitioner"@en ;
    ns1:inverseOf "nimmt teil an als Petent"@de ;
    rdfs:domain :Gnadenerweis ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Bezeichnet in der Regel die Person, die als Bittsteller an die Päpstliche Kurie herantritt. Nicht immer identisch mit dem Autor/Verfasser der Bittschrift. Das Repertorium Germanicum behandelt auch Ortsartikel als Petentenviten."@de .

:hat_Pfruende a owl:ObjectProperty ;
    rdfs:label "hat Pfründe"@de,
        "has benefice"@en ;
    rdfs:domain :Person ;
    rdfs:range :Pfruende ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einer Person eine Pfründe zu und ist für alle Inhaber kirchlicher Ämter (spezifiziert) beziehungsweise eines beneficium / benef. (unspezifiziert) zu verwenden."@de .

:hat_Pfruendenanwaerter a owl:ObjectProperty ;
    rdfs:label "hat Pfründenanwärter"@de,
        "had benefice candidate"@en ;
    ns1:inverseOf "nimmt teil an als Pfründenanwärter"@de ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz von Activity mit einer Person, die als Pfründenanwärter auftritt."@de ;
    skos:editorialNote "Ein Pfründenanwärter ist eine Person, die Anspruch auf eine Pfründe erhebt oder sich um eine solche bewirbt. Hiermit ist explizit nicht der Petent gemeint, sondern eine Person, die z.B. im Rahmen einer Gerichtsverhandlung als Pfründenanwärter auftritt oder bezeichnet wird."@de ;
    skos:example """Stephanus Bittinger ist in diesem Kontext ein Pfründenanwärter;  Johannes Wassemberg der Petent:

RG VIII 03783: Johannes Wassemberg (Wassenberg(h), Wasserberg) cler. Argent. qui vig. gr. expect. perp. vicar. par. eccl. in Tungsenheim Argent. dioc. (cuius fruct. satis modici val. ) vac. p. o. Henrici Grummel de Hagennowe acc. quarum coll. ad Georgium Zorn prep. eccl. s. Petri iunior. Argent. spectat quem Stephanus Bittinger cler. pretextu gr. expect. ad parendum proc. requisivit: de n. prom. ad 2 an. 6. apr. 1462 S 549 290rs."""@la .

:hat_Pfruendenentzieher a owl:ObjectProperty ;
    rdfs:label "hat Pfründenentzieher"@de ;
    rdfs:domain :Pfruendenentzug ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Eine Person, die jemandem die Pfründe entzieht oder entzogen hat."@de .

:hat_Pfruendenpflicht a owl:ObjectProperty ;
    rdfs:label "hat Pfründenpflicht"@de,
        "has benefice duty"@en ;
    rdfs:domain :Pfruende ;
    rdfs:range :Pfruendenpflicht ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einer Pfründe eine Pfründenpflicht zu und dient der Beschreibung der mit der Pfründe verbundenen Verpflichtungen, insbesondere der Residenzpflicht oder der Seelsorge."@de .

:hat_Pfruendenstatus a owl:ObjectProperty ;
    rdfs:label "hat Pfründenstatus"@de,
        "has benefice state"@en ;
    rdfs:domain :Pfruende ;
    rdfs:range :Pfruendenstatus ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Die Property weist einer Instanz von Pfründe einen Pfründenstatus zu, der sich auf das Einkommen und den Besetzungsstatus beziehen kann."@de ;
    skos:editorialNote "Sie ist insbesondere für Instanzen von E39 Akteur und Pfründe relevant."@de .

:hat_Pfruendenverlierer a owl:ObjectProperty ;
    rdfs:label "hat Pfründenverlierer"@de,
        "had benefice holder deprived"@en ;
    ns1:inverseOf "nimmt teil an als Pfründenverlierer"@de ;
    rdfs:domain :Pfruendenentzug ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz der Activity Pfründenentzug mit der Person, der die Pfründe entzogen worden ist."@de .

:hat_Pfruendenwert a owl:ObjectProperty ;
    rdfs:label "hat Pfründenwert"@de,
        "has benefice value"@en ;
    rdfs:domain :Pfruende ;
    rdfs:range :Pfruendenschaetzwert ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einer Pfründe einen Pfründenschätzwert zu, der die geschätzte Höhe des jährlichen Einkommens der jeweiligen Pfründe angibt."@de .

:hat_Prozessausgang a owl:ObjectProperty ;
    rdfs:label "hat Prozessausgang"@de,
        "has case outcome"@en ;
    rdfs:domain :Gerichtsprozess ;
    rdfs:range :Prozessausgang ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einem Gerichtsprozess einen Prozessausgang zu und dient der Beschreibung des Ergebnisses oder Abschlusses des Gerichtsverfahrens."@de .

:hat_Quellenbeleg a owl:ObjectProperty ;
    rdfs:label "hat Quellenbeleg"@de ;
    rdfs:domain :RG-Strukturelement ;
    rdfs:range :Quellenbeleg ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Die Property verknüpft eine Instanz von RG-Strukurelement (Kopf, Regest) mit einer Instanz der Klasse Quellenbeleg."@de ;
    skos:editorialNote "Jedes RG-Strukturelement muss einen Quellenbeleg zugeordnet bekommen."@de .

:hat_Quittierer a owl:ObjectProperty ;
    rdfs:label "hat Quittierer"@de ;
    rdfs:domain :Quittung ;
    rdfs:range :Kurie ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Die Kurie, die eine Geldzahlung quittiert."@de .

:hat_RG-ID a owl:DatatypeProperty ;
    rdfs:label "hat RG-ID"@de,
        "has RG-ID"@en ;
    rdfs:domain :RG-Strukturelement ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz von RG-Strukturelement (Kopf, Regest) eine RG-ID als Zeichenkette zu, wenn in ihm ein Ereignis vorkommt."@de .

:hat_RG_Stellenverweis a owl:DatatypeProperty ;
    rdfs:label "hat RG Stellenverweis"@de,
        "has bibliographic reference"@en ;
    rdfs:domain :RG-Strukturelement ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "\"hat RG Stellenverweis\" stellt eine Beziehung zwischen einer Instanz von RG-Struktureinheit (Kopf, Regest) und einem String her, der ihre Position im Repertorium Germanicum (Band- und Seitenangabe) angibt."@de ;
    skos:editorialNote "Da die Seitenzahlen bisher noch nicht zur Verfügung stehen, muss erstmal \"unbekannt\" als Range für jedes RG-Strukturelement angegeben werden."@de .

:hat_Rechtsbeistand a owl:ObjectProperty ;
    rdfs:label "hat Rechtsbeistand"@de,
        "had legal counsel"@en ;
    ns1:inverseOf "nimmt teil an als Rechtsbeistand"@de ;
    rdfs:domain :Gerichtsprozess ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Prozessbeteiligten ;
    skos:definition "Diese Property verbindet eine Instanz der Activity Gerichtsprozess mit einer Person, die einen Kläger oder Beklagten in einem Gerichtsprozess unterstützt."@de .

:hat_Rechtsklausel a owl:ObjectProperty ;
    rdfs:label "hat Rechtsklausel"@de,
        "has legal clause"@en ;
    rdfs:range :Non-Obstanz ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse E7 Aktivität und einer Non-Obstanz-Formel her."@de .

:hat_Rechtsstatus a owl:ObjectProperty ;
    rdfs:label "hat Rechtsstatus"@de ;
    rdfs:domain owl:Thing ;
    rdfs:range :Rechtsstatus ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Die Property weist einer Instanz von Akteur einen Rechtsstatus (z.B. exempt) zu."@de .

:hat_Resignationsempfaenger a owl:ObjectProperty ;
    rdfs:label "hat Resignationsempfänger"@de,
        "had resignation recipient"@en ;
    ns1:inverseOf "nimmt teil an als Resignationsempfänger"@de ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz von Activity mit einer Person, in deren Hände ein Amt resigniert wurde."@de .

:hat_Resignierenden a owl:ObjectProperty ;
    rdfs:label "hat Resignierenden"@de ;
    rdfs:domain :Resignation ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Eine Person, die ein Amt niederlegt."@de .

:hat_Schuldner a owl:ObjectProperty ;
    rdfs:label "hat Schuldner"@de,
        "had debtor"@en ;
    ns1:inverseOf "nimmt teil an als Schuldner"@de ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz von Activity mit einer Person, die als Schuldner auftritt."@de ;
    skos:editorialNote "Hiermit ist explizit nicht der Petent gemeint, sondern eine Person, die z.B. im Rahmen einer Gerichtsverhandlung als Schuldner auftritt oder bezeichnet wird."@de .

:hat_Streitgegenstand a owl:ObjectProperty ;
    rdfs:label "hat Streitgegenstand"@de,
        "has subject of litigation"@en ;
    rdfs:domain :Gerichtsprozess ;
    rdfs:range owl:Thing ;
    rdfs:subPropertyOf :hat_Gegenstand ;
    skos:definition "Diese Property ordnet einem Gerichtsprozess eine Sache zu, um die sich mindestens zwei Parteien in diesem Gerichtsprozess streiten."@de ;
    skos:example "Gerichtsprozess hat eine Pfründe zum Streitgegenstand."@de .

:hat_Vakanzgrund a owl:ObjectProperty ;
    rdfs:label "hat Vakanzgrund"@de,
        "has vacancy reason"@en ;
    rdfs:domain :Pfruende ;
    rdfs:range :Vakanzgrund ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer vakanten Pfründe und einer Instanz eines Vakanzgrundes her, der den Grund für die Vakanz angibt."@de .

:hat_Vater a owl:ObjectProperty ;
    rdfs:label "hat Vater"@de,
        "has father"@en ;
    ns1:inverseOf "hat Kind"@de ;
    rdfs:domain :Person ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Familienbeziehung_zu ;
    skos:definition "Diese Property stellt die Beziehung zwischen zwei Instanzen der Klasse Person her, wobei die eine Person als Vater der anderen Person bezeichnet wird."@de .

:hat_Vorname a owl:ObjectProperty ;
    rdfs:label "hat Vorname"@de,
        "has given name"@en ;
    rdfs:domain :Person ;
    rdfs:range :Vorname ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse Person und einer Instanz von Vorname her."@de ;
    skos:example "Johannes (RG VI 01496)"@la .

:hat_Vornamensvariante a owl:ObjectProperty ;
    rdfs:label "hat Vornamensvariante"@de ;
    rdfs:domain :Person ;
    rdfs:range :Vorname ;
    rdfs:subPropertyOf owl:topObjectProperty .

:hat_WIAG-ID a owl:DatatypeProperty ;
    rdfs:label "hat WIAG-ID"@de ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz der Ontologie eine WIAG-ID als Zeichenkette zu."@de .

:hat_Waehrung a owl:ObjectProperty ;
    rdfs:label "hat Währung"@de ;
    rdfs:domain :Geldsumme ;
    rdfs:range :Waehrung ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse E97 Geldbetrag und der Instanz der Klasse E98 Währung her, in der dieser Betrag gemessen ist.\" This property establishes the relationship between an instance of E97 Monetary Amount and the instance of E98 Currency that it is measured in.\" (CIDOC)"@en ;
    skos:editorialNote "http://www.cidoc-crm.org/cidoc-crm/P180_has_currency"@en .

:hat_Weihegrad a owl:ObjectProperty ;
    rdfs:label "hat Weihegrad"@de,
        "has order"@en ;
    rdfs:domain :Person ;
    rdfs:range :Weihegrad ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einer Person einen Weihegrad zu."@de .

:hat_Weihempfaenger a owl:ObjectProperty ;
    rdfs:label "hat Weihempfänger"@de,
        "had ordination recipient"@en ;
    ns1:inverseOf "nimmt teil an als Weihempfänger"@de ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz von Activity mit einer Person, die eine Weihe empfangen hat."@de .

:hat_Weihspender a owl:ObjectProperty ;
    rdfs:label "hat Weihspender"@de ;
    rdfs:domain :Weiheempfang ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Eine Person, die jemandem eine Weihe spendet."@de .

:hat_Wikidata-ID a owl:DatatypeProperty ;
    rdfs:label "hat Wikidata-ID"@de ;
    rdfs:domain owl:Thing ;
    rdfs:range xsd:string ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz der Ontologie eine Wikidata-ID als Zeichenkette zu."@de .

:hat_Zahler a owl:ObjectProperty ;
    rdfs:label "hat Zahler"@de ;
    rdfs:domain :Geldzahlung ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Eine Instanz von Akteur, die eine Geldzahlung leistet."@de .

:hat_Zahlungsbeauftragten a owl:ObjectProperty ;
    rdfs:label "hat Zahlungsbeauftragten"@de,
        "had payment proxy"@en ;
    ns1:inverseOf "nimmt teil an als Zahlungsbeauftragter"@de ;
    :stringInRG "solv. p."@la,
        "solv. p. m."@la ;
    rdfs:domain :Geldzahlung ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz der Activity Geldzahlung mit einer Person, die für eine andere Person die Ausführung der Geldzahlung übernommen hat."@de ;
    skos:editorialNote "Ein Zahlungsbeauftragter ist eine Person, die vom Zahler (meist der Petent) mit der Begleichung von Geldschulden an der Kurie beauftragt wurde. Im RG eingeleitet durch \"solv. p. m. + Personenname\" o. Ä."@de ;
    skos:example "RG III 00213: […] solv. p. m. Georgii Vredelant 20 fl. […]"@la .

:hat_Zahlungsempfaenger a owl:ObjectProperty ;
    rdfs:label "hat Zahlungsempfänger"@de,
        "had payment recipient"@en ;
    ns1:inverseOf "nimmt teil an als Zahlungsempfänger"@de ;
    rdfs:domain :Geldzahlung ;
    rdfs:range :Akteur ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz der Activity Geldzahlung mit einem Akteur, der das Geld erhält."@de .

:hat_Zahlungsmodalitaet a owl:ObjectProperty ;
    rdfs:label "hat Zahlungsmodalität"@de ;
    rdfs:domain :Geldzahlung ;
    rdfs:range :Zahlungsmodalitaet ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Die Property ermöglicht eine Auskunft darüber, ob eine Geldzahlung als Voll- oder nur als Teilzahlung geleistet wurde."@de .

:hat_Zahlungszusager a owl:ObjectProperty ;
    rdfs:label "hat Zahlungszusager"@de ;
    rdfs:domain :Zahlungsverpflichtung ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Eine Instanz von Akteur, die sich zu einer Geldzahlung verpflichtet."@de .

:hat_Zeugen a owl:ObjectProperty ;
    rdfs:label "hat Zeugen"@de,
        "had witness"@en ;
    ns1:inverseOf "nimmt teil an als Zeuge"@de ;
    rdfs:domain :Ereignis ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz von Event mit einer Person, die als Zeuge agiert."@de ;
    skos:editorialNote "Zeugen können in Gerichtsprozessen auftreten, aber auch im Kontext von Zahlungen und Obligationen, siehe Beispiele. Manchmal ist der Kontext auch unbestimmt. Deshalb ist diese Property keine Subproperty von Prozessbeteiligter."@de ;
    skos:example "Adolphus filius ducis Cleven. testis 21. febr. 1440 DC 20 141r."@la,
        "Jacobus Nedermolen cler. Colon. dioc. testis super quadam oblig. 28 iul. 1409 M 8."@la,
        "Johannes de Bulgaro cler. Colon. dioc. testis super quadam solut. 8 oct. 1409 M 11v."@la .

:hat_Zielort a owl:ObjectProperty ;
    rdfs:label "hat Zielort"@de,
        "has destination"@en ;
    rdfs:domain :Entsendung ;
    rdfs:range :Ort ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einer Instanz von Entsendung einen Zielort zu und bezeichnet so den Ort, an den die entsandte Person gelangt oder gelangen soll."@de .

:hat_abweichenden_Gnadenempfaenger a owl:ObjectProperty ;
    rdfs:label "hat abweichenden Gnadenempfänger"@de ;
    rdfs:domain :Gnadenerweis ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "In den allermeisten Ereignissen vom Typ Gnadenerweis ist der Petent auch gleichzeitig der Gnadenempfänger. Manchmal kommt es jedoch vor, dass ein Petent für eine andere Person um eine Gnade bittet. Der Begünstigte wird über diese Property mit dem Ereignis verbunden."@de .

:hat_akademischen_Grad a owl:ObjectProperty ;
    rdfs:label "hat akademischen Grad"@de,
        "has academic degree"@en ;
    rdfs:domain :Person ;
    rdfs:range :Akademischer_Grad ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse Person und einer Instanz der Klasse Akademischer Grad her und gibt an, welchen akademischen Grad die Person erworben hat."@de .

:hat_beantragte_Dauer a owl:DatatypeProperty ;
    rdfs:label "hat beantragte Dauer"@de,
        "has requested duration"@en ;
    rdfs:range xsd:duration ;
    rdfs:subPropertyOf :hat_Dauer ;
    skos:definition "Diese Data Property ordnet einer Instanz von Activity eine beantragte Dauer zu und dient der Angabe des zeitlichen Umfangs einer beantragten Bewilligung (z.B. Ablass)."@de ;
    skos:example "7 an.: RG IX 00159: […] de indulg. 7 an. pro d. eccl. sive capel., Conc. de 3 an."@la .

:hat_bewilligte_Dauer a owl:DatatypeProperty ;
    rdfs:label "hat bewilligte Dauer"@de,
        "has granted duration"@en ;
    rdfs:range xsd:duration ;
    rdfs:subPropertyOf :hat_Dauer ;
    skos:definition "Diese Data Property ordnet einer Instanz von Activity eine bewilligte Dauer zu und dient der Angabe des zeitlichen Umfangs einer gewährten Bewilligung (z.B. Ablass)."@de ;
    skos:example "Conc. de 3 an.: RG IX 00159: […] de indulg. 7 an. pro d. eccl. sive capel., Conc. de 3 an."@la .

:hat_kirchlichen_Stand a owl:ObjectProperty ;
    rdfs:label "hat kirchlichen Stand"@de,
        "has ecclesiastical state"@en ;
    rdfs:domain :Person ;
    rdfs:range :Kirchlicher_Stand ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ordnet einer Person einen kirchlichen Stand zu und dient der Einordnung des kirchenrechtlichen Status, wobei als Ausprägungen Laie oder Kleriker verwendet werden."@de .

:hat_kuriale_Ueberlieferungseinheit a owl:ObjectProperty ;
    rdfs:label "hat kuriale Überlieferungseinheit"@de ;
    rdfs:domain :Fundstelle ;
    rdfs:range :Kuriale_Ueberlieferungseinheit ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property verknüpft eine Instanz der Klasse Fundstelle mit einer Instanz einer Unterklasse von Kuriale Überlieferungseinheit."@de .

:hat_sozialen_Stand a owl:ObjectProperty ;
    rdfs:label "hat sozialen Stand"@de,
        "has social status"@en ;
    rdfs:domain :Person ;
    rdfs:range :Sozialer_Stand ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse Person und einer Instanz des sozialen Standes her und weist der Person einen sozialen Stand zu."@de .

:hat_studiert_an a owl:ObjectProperty ;
    rdfs:label "hat studiert an"@de,
        "studied at"@en ;
    rdfs:domain :Person ;
    rdfs:range :Universitaet ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property verbindet eine Person mit einer Universität, an der sie studiert hat."@de .

:ist_Mitglied_einer_Institution a owl:ObjectProperty ;
    rdfs:label "ist Mitglied einer Institution"@de,
        "is a member of an institution"@en ;
    rdfs:domain :Person ;
    rdfs:range :Institution ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen einer Instanz der Klasse Person und einer Institution her und gibt an, dass die Person Mitglied dieser Institution ist."@de .

:ist_nachgeordnetes_Ereignis_in a owl:ObjectProperty ;
    rdfs:label "ist nachgeordnetes Ereignis in"@de,
        "is subordinate event in"@en ;
    rdfs:domain :Ereignis ;
    rdfs:range :RG-Strukturelement ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition """„ist nachgeordnetes Ereignis in“ verbindet ein Ereignis mit dem RG-Strukturelement (Kopf oder Regest), in dem es vorkommt. 

Nachgeordnete Ereignisse sind solche, die zwar in den kurialen Überlieferungseinheiten und folglich in den RG-Strukturelementen vorkommen, aber nicht Anlass der Registrierung waren."""@de ;
    skos:editorialNote "Das zu einem nachgeordneten Ereignis gehörende Fundstellendatum kann in der Regel nur als terminus ante quem zur Datierung des Ereignisses herangezogen werden."@de,
        "Nachgeordnete Ereignisse können im Kopf der Petentenvita und in den Regesten (Untereinträgen) vorkommen."@de .

:ist_zentrales_Ereignis_in a owl:ObjectProperty ;
    rdfs:label "ist zentrales Ereignis in"@de,
        "is central event in"@en ;
    rdfs:domain :Ereignis ;
    rdfs:range :Regest ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition """„ist zentrales Ereignis in“ verbindet ein Ereignis mit dem RG-Strukturelement (nur in einem Regest, nie Kopf), in dem es vorkommt.

Zentrale Ereignisse, eins oder mehrere pro Regest, sind der Grund für die ursprüngliche Aufnahme des Ereignisses in die kuriale Überlieferungseinheit."""@de,
        "„ist zentrales Ereignis in“ verbindet ein Ereignis mit dem RG-Strukturelement, in dem es vorkommt."@de .

:ledig a :Familienstand,
        owl:NamedIndividual ;
    rdfs:label "ledig"@de ;
    :stringInRGX "n. coniug."@la,
        "n. coniugatus"@la,
        "non coniugatus"@la ;
    skos:definition "Eine Person ist nicht verheiratet."@de ;
    skos:editorialNote "Anzunehmen für alle Mönche, Nonnen und Personen, die die höheren Weihen empfangen haben und damit zum Zölibat verpflichtet sind."@de ;
    skos:example "RG I 02811: Nicolaus Blesi de Mers cler. Trever. dioc. S 57 74 v cler. non coniugatus: tab. off. 1 dec. 1379 A 224 253."@la .

:maennlich a :Geschlecht,
        owl:NamedIndividual ;
    rdfs:label "männlich"@de ;
    skos:definition "Männlich bezeichnet im Kontext des Repertorium Germanicum eine Geschlechtszuschreibung, die aus dem Vornamen oder aus grammatischen Merkmalen der Quelle (z. B. Pronomen) auf eine männliche Person schließen lässt."@de .

:maior_prebenda a owl:Class ;
    rdfs:label "maior_prebenda"@de ;
    :stringInRG "maior. preb."@la,
        "preb. maior."@la ;
    rdfs:subClassOf :Praebende ;
    skos:definition "Stiftspfründe mit höheren Einkünften, oft höherem Rang oder Stimmrecht im Kapitel."@de .

:minor_prebenda a owl:Class ;
    rdfs:label "minor_prebenda"@de ;
    :stringInRG "min. preb."@la,
        "preb. min."@la ;
    rdfs:subClassOf :Praebende ;
    skos:definition "Stiftspfründe mit geringeren Einkünften, häufig für jüngere oder nachrangige Kanoniker."@de .

:mit_Anwartschaft_auf_Praebende a :Pfruendenstatus_Einkommen,
        owl:NamedIndividual ;
    rdfs:label "mit Anwartschaft auf Präbende"@de ;
    :stringInRG "cum reserv. preb."@la,
        "cum reservatione preb."@la,
        "s. e. p."@la,
        "sub expect."@la ;
    skos:definition "Ein kirchliche Stelle wird mit Anwartschaft auf eine Präbende vergeben."@de ;
    skos:editorialNote "Nicht zu verwechseln mit dem Gnadenerweis \"Expektanz\", der auch den string expect. beinhaltet."@de ;
    skos:example "RG III 00180: Adolphus Bomel mag. script. litt. ap. fam. abbrev. exten. gr. de can. eccl. s. Andree Colon. et s. Victoris Xancten. Colon. dioc. cum reserv. preb. alterius d. ecclesiarum ad preb. utriusque eccl. 25 mai. 1410 L 145 243v."@la,
        "RG V 00144: Albertus ( com. ) de Otingen (Ottingen, Ocingen) de com. gen.: de perinde valere gr. expect. s.d. 24. apr. 31 ad can. sub expect. preb. eccl. Herbip. et eccl. Bamberg. ac si tunc cler. fuisset; n.o. can. et preb. eccl. Argent. (15 m. arg. ) 11. mai. 1433 S 286 243v."@la .

:mit_Praebende a :Pfruendenstatus_Einkommen,
        owl:NamedIndividual ;
    rdfs:label "mit Präbende"@de ;
    :stringInRG "et preb."@la ;
    skos:definition "Ein kirchliche Stelle wird mit einer Präbende vergeben."@de ;
    skos:example "RG VII 00005: Adam Derslai de Dambrowa (A. de D., Dambrowo, Dambarwo) rect. par. eccl. de Scarzeuo Poznan. dioc. de nob. gen. ex utr. par. prov. de can. et preb. eccl. Lancicien. Gneznen. dioc. vac. p. o. Alberti de Rythwnacii cubic. (16 m. arg. ) 25 iun. 1458 V 453 61vs."@la .

:motu_proprio a owl:Class ;
    rdfs:label "motu proprio"@de ;
    :stringInRG "motu pr."@la,
        "motu proprio"@la ;
    rdfs:subClassOf :Expeditionsmodalitaet ;
    skos:definition "Motu proprio bezeichnet eine päpstliche Verfügung, die vorgeblich aus eigenem Antrieb des Papstes und nicht im üblichen Reskriptionsverfahren ergeht. Vgl. Bearbeitungshinweise, S. 27. Die Formulierung kann besonderes päpstliches Wohlwollen anzeigen."@de ;
    skos:example "RG IV 00137: Albertus Varentrapp decr. doct. prov. motu proprio de can. et preb. Leod. contra Fridericum Deys aud. el. Lavant. 22 apr. 1422 S 163 10r, L 227 13v."@la,
        "RG VII 00023: Agapitus Cincii (de Rusticis) mag., can. basilice Principis appl. de Urbe, utr. iur. doct., cap. ap. et aud. de adm. cessione motu pr. can. et preb. eccl. s. Johannis ev. Leod., quos vig. gr. expect. acc. litig. desuper contra mag. Adrianum Hee script. et fam. ap., et de reserv. ann. pens. 24 fl. adc. sup. fruct. et de revalidanda gr. expect. 19 iul. 1456 S 492 123vss."@la .

:ohne_Praebende a :Pfruendenstatus_Einkommen,
        owl:NamedIndividual ;
    rdfs:label "ohne Präbende"@de ;
    :stringInRG "absque preb."@la,
        "sine preb."@la ;
    skos:definition "Ein kirchliche Stelle wird ohne eine Präbende vergeben."@de ;
    skos:example "RG IV 01497: Cristannus Stingelheymer cler. Ratisbon. lic. in art. de nob. gen. in curia presens ref. sup. d. can. et preb. Ratisbon. c. expressione can. absque preb. eccl. colleg. in Mosporg Frising. dioc. 27 mart. 1428 S 224 137v."@la,
        "RG V 06085: Johannes (Czumrade) de Franc(k)fordia cler. Magunt. dioc., mag. in art. et bac. in decr. de lic. ut decan. eccl. s. Martini Wisalien. ( sup. quo litig. in R. cur. ) unac. scolastr. eccl. s. Castoris Confluentie Trever. dioc. (quam obtin. ) retin. val. ad vitam; n.o. d. decan. sine preb., d. scolastr., premissaria in eccl. in Rodhem Herbip. dioc. (insimul 24 m. arg. ) et can. c. reserv. preb. prime vacat. d. eccl. s. Castoris 19. mai. 39 S 357 300r, de ref. 26. iun. 1439 S 359 104vs."@la .

ns1:inverseOf a owl:AnnotationProperty ;
    rdfs:label "owl:inverseOf"@de ;
    skos:definition "Diese Annotation Property dient der Deklaration zweier Properties als invers zueinander."@de .

:parafrenarius a owl:Class ;
    rdfs:label "parafrenarius"@de ;
    :stringInRGX "parafrenarius"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein parafrenarius ist ein Amtsträger einer päpstlichen oder kardinalizischen Hofhaltung, der für das Reittier seines Herrn zuständig war, es sattelte und am Zügel führte. Vgl. Claudia Märtl, „Die sedia gestatoria der Päpste“, in: Tragsessel in europäischen Herrschaftszentren, 1. Aufl., 2020, S. 17–48, hier S. 30."@de ;
    skos:example "RG VII 00406: Conradus Rasoris cler. Magunt. dioc. fam. ap. parafrenarius et fam. ap.: motu pr. de off. cursoris ap. vac. p. o. Petri Malet (Mallot) cler. Camerac. dioc., gratis 2 sept. 1456 S 493 13v, V 465 206rs."@la .

:prepos_eccl_Ripen a :Pfruende,
        owl:NamedIndividual ;
    rdfs:label "prepos. eccl. Ripen."@de .

:procurator_audientiae_contradictarum a owl:Class ;
    rdfs:label "procurator audientiae contradictarum"@de ;
    :stringInRGX "procur. audientie contradictarum"@la ;
    rdfs:subClassOf :Kurienprokurator ;
    skos:definition "Ein Prokurator der Audientia litterarum contradictarum ist ein förmlicher Kurienprokurator, der an der Audientia litterarum contradictarum tätig war"@de ;
    skos:example "RG IV 00482: Andreas Stachouispetrzikouis ( al. Petrzicouis, Petrikouitz, de Domaslauitz) cler. Wratislav. de officio procur. audientie contradictarum vac. p. prom. Ulrici Werneri ad sacerd. 3 febr. 1420 S 138 143v."@la .

:procurator_causarum a owl:Class ;
    rdfs:label "procurator causarum"@de ;
    :stringInRG "procur. caus."@la,
        "procur. causarum"@la ;
    rdfs:subClassOf :Kurienprokurator ;
    skos:definition "Ein procurator causarum ist ein Prokurator, der an der Rota als bevollmächtigter Vertreter in Prozesssachen tätig war. Vgl. Th. Frenz, „Procurator“, in: LexMA 7, Sp. 238."@de ;
    skos:example "RG VI 01131: Eneas (Silvius de Senis) subdiac. pape et ap. sed. oblig. sup. serv. eccl. Tergest. p. Johannem Tolner procur. caus. can. Leod. <et Henricum Senftlebin script. ap.> 5. iun. 1447 OC 7 10r, OS 76 29v."@la .

:procurator_fiscalis a owl:Class ;
    rdfs:label "procurator fiscalis"@de ;
    :stringInRGX "procuratoris fiscalis cam. ap."@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein procurator fiscalis ist ein Bediensteter der apostolischen Kammer, vgl. RG 3, S. 29*."@de ;
    skos:example "RG VI 02423: Jacobus abb. mon. s. Pauli Traiect. ad relationem Michaelis de Prato procuratoris fiscalis cam. ap. m. proc. contra eum, qui Everardo Zudembalch collect. n. solv. ann. 14. iul. 1453 DC 27 89vs."@la .

:procurator_penitentiarie a owl:Class ;
    rdfs:label "procurator penitentiarie"@de ;
    :stringInRG "procur. litt. penit."@la ;
    rdfs:subClassOf :Kurienprokurator ;
    skos:definition "Ein procurator penitentiarie ist ein Prokurator, der an der Pönitentiarie als bevollmächtigter Vertreter in dort behandelten Gnaden- oder Gewissenssachen tätig war."@de ;
    skos:example "RG V 00343: Andreas Vincentii (Vincencii) de Gras(s)chowicz cler. Wratislav. dioc., procur. litt. penit., p. 16 an. R. cur. secutus, nullum benef. pacifice obtin. de can. et preb. eccl. Wratislav. (12 m. arg. ) vac. p.o. Petri Wolframi sive p. inhabil. cuiusdam eorum occupatoris propter def. nat. ( armig., monial. o. Prem. ); n.o. lite sup. par. eccl. in Laer (Laen) d. dioc. (4 m. arg., quam n. possidet) 7. ian. 33 S 282 63vs, de ref. c. express. quod Andreas Scoda (de armig. et monial. o. Prem. ) eos p. 3 an. detin. 25. ian. 1433 S 283 17vs."@la .

:rationi_congruit a owl:Class ;
    rdfs:label "rationi congruit"@de ;
    :stringInRG "rationi congruit"@la ;
    rdfs:subClassOf :Expeditionsmodalitaet ;
    skos:definition "Rationi congruit bezeichnet eine Arenga päpstlicher Urkunden, die bereits genehmigt waren, wegen des Todes des Papstes und der damit verbundenen Einstellung des Kanzleibetriebs in der Sedisvakanz jedoch nicht mehr expediert werden konnten und unter einem späteren Papst bei fortbestehender Gültigkeit der Signatur expediert wurden. Vgl. Frenz, Papstdiplomatik."@de ;
    skos:example "RG VII 00002: Abel Calthoff laic. Colon. et Margareta eius ux. alt. port. rationi congruit 17 iun. 1454 L 502 258rs."@la .

:reformatio a owl:Class ;
    rdfs:label "reformatio"@de ;
    :stringInRG "correct."@la,
        "ref."@la ;
    :stringInRGX "reformatio"@la ;
    rdfs:subClassOf :Nachbesserung ;
    skos:definition "Eine reformatio ist die nachträgliche Berichtigung oder Ergänzung einer fehlerhaften oder unvollständigen Supplik, damit auf ihrer Grundlage die entsprechenden päpstlichen Schreiben ausgefertigt werden können. Vgl. Bearbeitungshinweise, S. 54."@de ;
    skos:editorialNote "Die Abkürzung correct. kann je nach Kontext für den Gnadenerweis \"reformatio\", d.h. einer Anpassung eines päpstlichen Briefes, oder für das kuriale Amt des Korrektors stehen."@de .

:revalidatio a owl:Class ;
    rdfs:label "revalidatio"@de ;
    :stringInRG "reval."@la,
        "revalid."@la ;
    :stringInRGX "revalidatio"@la ;
    rdfs:subClassOf :Nachbesserung ;
    skos:definition "Eine revalidatio ist die Bekräftigung oder Wiederherstellung der Gültigkeit einer früher gewährten Expektanz. Sie steht im RG häufig im Zusammenhang mit weiteren Regelungen. Vgl. Bearbeitungshinweise, S. 55f."@de .

:servitium_commune a owl:Class ;
    rdfs:label "servitium commune"@de ;
    :stringInRG "com. serv."@la,
        "serv. com."@la ;
    rdfs:subClassOf :Servitienzahlung ;
    skos:definition "Das servitium commune ist eine von Bischöfen und Äbten mit jährlichen Einkünften von mindestens 100 Florenen zu leistende Abgabe aus den Erträgen des ersten Jahres, die zwischen Papst und Kardinälen aufgeteilt wurde. Vgl. Bäumer, „Servitien“, in: LexMA 7, Sp. 1795."@de ;
    skos:editorialNote "über alle Bände"@de .

:servitium_commune_et_minutum a owl:Class ;
    rdfs:label "servitium commune et minutum"@de ;
    :stringInRG "serv. com. et min."@la ;
    rdfs:subClassOf :Servitienzahlung ;
    skos:definition "Servitium commune et minutum bezeichnet eine Zahlung, bei der sowohl das servitium commune als auch das servitium minutum gemeinsam entrichtet werden."@de ;
    skos:editorialNote "hauptsächlich im RG IV in dieser Kombination und einmal in RG VII, ansonsten über alle Bände einzeln serv. comm. oder serv. min."@de .

:servitium_minutum a owl:Class ;
    rdfs:label "servitium minutum"@de ;
    :stringInRG "min. serv."@la,
        "serv. min."@la ;
    rdfs:subClassOf :Servitienzahlung ;
    skos:definition "Das servitium minutum ist eine zusätzlich zum servitium commune zu entrichtende Abgabe, deren Höhe 3,5 % bzw. 5 % des servitium commune betrug und die für die Beamten der Kanzlei bestimmt war. Vgl. Bäumer, „Servitien“, in: LexMA 7, Sp. 1795."@de ;
    skos:editorialNote "über alle Bände"@de .

:sola_signatura a owl:Class ;
    rdfs:label "sola signatura"@de ;
    :stringInRG "sola sign."@la,
        "sola signatura"@la ;
    rdfs:subClassOf :Expeditionsmodalitaet ;
    skos:definition "Sola signatura bezeichnet die Erledigung einer Supplik allein durch Signatur auf der Supplik selbst, ohne dass eine gesonderte Urkunde ausgestellt wird."@de ;
    skos:example "RG V 00374: Anna Thorn Wladislav. dioc. de lic. elig. confess., mort. artic., disp. sup. ieiunio et sola signatura 20. decb. 36 S 329 218r, de eodem 13. apr. 1437 S 342 134v."@la .

:stringInRG a owl:AnnotationProperty ;
    rdfs:label "stringInRG"@de ;
    skos:definition "Diese Annotation Property dient der Angabe eines Strings aus dem RG, der einer Klasse oder Instanz einen konkreten sprachlichen Ausdruck zuweist. Der Anspruch eines exakten Matches gilt dabei insbesondere für RG-Abkürzungen (z. B. disp.) sowie für feste Formulierungen (z.B. aud. litt. contradictarum)."@de ;
    skos:editorialNote """Die Angaben sind nicht vollständig (disp., dispensatione, dispensatum [...]). 

Oft sind Wörter durch Konjugation bzw. Deklination leicht abgewandelt.

Bei sprachlichen Ausdrücken, die aus mehr als einem Wort bestehen, können die Bestandteile in unterschiedlicher Reihenfolge erscheinen. 

Durch doppelte Belegung derselben Abkürzung (z.B. d.) im RG, können Verwechslungen auftreten."""@de .

:stringInRGX a owl:AnnotationProperty ;
    rdfs:label "stringInRGX"@de ;
    skos:definition "Diese Annotation Property dient der Angabe eines Strings aus dem RG, der einer Klasse beispielhaft einen sprachlichen Ausdruck zuweist. Sie wird verwendet, wenn eine vollständige Erfassung aller im RG vorkommenden Bezeichnungen oder Formulierungsvarianten nicht praktikabel ist. Der angegebene String kann dabei ein exaktes Match im Sinne von stringInRG sein, zugleich aber auf weitere mögliche Deklinations- oder Flexionsvarianten verweisen (z. B. Dispens: dispensatio, dispensationis, ...), oder ein einzelnes Beispiel für eine Klasse darstellen, deren weitere Belege im RG in teilweise stark abweichenden Formulierungen erscheinen können (z. B. Rückerstattung von bereits geleisteten Zahlungen: recip. 20 fl. adc. quos dudum solvit)."@de .

:surrogatio_ad_ius a owl:Class ;
    rdfs:label "surrogatio ad ius"@de ;
    :stringInRG "surrog. ad ius"@la ;
    rdfs:subClassOf :Pfruendenvergabe ;
    skos:definition "Eine surrogatio ad ius ist eine Bitte in einem Pfründenprozess, in die Rechtsansprüche eines aus dem Prozess ausgeschiedenen Gegners an der strittigen Pfründe einzutreten. Sie ist häufig mit der Bitte um Provision mit dieser Pfründe verbunden. Vgl. Bearbeitungshinweise, S. 48."@de ;
    skos:editorialNote "\"Da [das] Ziel, in den Besitz der Pfründe zu gelangen, selbstverständlich ist, genügt für das Rep. Germ. die Formel de surrog. ad ius. Die Regestform ähnelt der von si neutri bzw. si nulli, jedoch wird hier regelmäßig der Vakanzgrund und der Pfründwert mit in die Narratio einbezogen, um unnötige Wiederholungen bzw. „klapperndes“ doppeltes ad (de surrog. ad ius ad ...) zu vermeiden. […] Eine Schwierigkeit ergibt sich daraus, dass in Fällen, wo vom Inhalt der Narratio eine Bitte um surrog. ad ius zu erwarten ist, dort statt dessen nur von einer provisio die Rede ist (während am Rand gelegentlich - unserer Erwartung entsprechend - „surrogatio“ vermerkt ist). Ob es sich tatsächlich um Surrogationen handelt oder um eine eigene (Neben)form, ist offen.\" (Bearbeitungshinweise, S. 48)"@de ;
    skos:example "RG IV 01559: Clemens Weysze de perinde valere surrog. ad ius Nicolai Tilonis in can. et mai. preb. Nuemburg. etiam vac. p. o. Gotfridi de Dulmen 2 ian. 1427 S 208 96v."@la .

:umstritten a :Pfruendenstatus_Besetzung,
        owl:NamedIndividual ;
    rdfs:label "umstritten"@de ;
    skos:definition "Umstritten ist der Status einer Pfründe, die mit \"super qua litigat\" o. Ä. beschrieben wird."@de ;
    skos:example "RG IV 00003: Abraham cler. Cracov. de conf. par. eccl. in Sandzeiiouicze Gneznen. dioc. vac. p. o. Martini Landach sup. qua litig. contra Paulum de Schorowo cler. 13 sept. 1419 S 131 141v."@la .

:unbekannt a owl:NamedIndividual ;
    rdfs:label "unbekannt"@de ;
    skos:definition "\"Namensstatus unbekannt\" umfasst Fälle, in denen der Name einer Person unbekannt ist; dieser Namensstatus kann durch ein „N.“ ausgedrückt werden."@de .

:verheiratet a :Familienstand,
        owl:NamedIndividual ;
    rdfs:label "verheiratet"@de ;
    :stringInRG "coniugatus"@la ;
    :stringInRGX "coniug."@la ;
    skos:definition "Eine Person ist verheiratet."@de ;
    skos:editorialNote "Ausgeschlossen für alle Kleriker mit höheren Weihen, Mönche und Nonnen."@de ;
    skos:example "RG IV 05832: Jacobus de Alphen cler. coniugatus Traiect. dioc. et uxor rem. plen. 3 nov. 1422 L 237 126v."@la .

:war_der_Tod_von a owl:ObjectProperty ;
    rdfs:label "war der Tod von"@de ;
    rdfs:domain :Tod ;
    rdfs:range :Person ;
    skos:definition "Diese Property verknüpft eine Instanz der Klasse E69 Tod mit der Instanz der Klasse E21 Person, die gestorben ist; eine Instanz von E69 Tod kann dabei mehrere Personen betreffen, etwa im Fall einer Schlacht oder eines Unglücks.\" This property links an instance of E69 Death to the instance of E21 Person that died. An instance of E69 Death may involve multiple people, for example in the case of a battle or disaster.\" (CIDOC)"@en ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/P100_was_death_of> .

:weiblich a :Geschlecht,
        owl:NamedIndividual ;
    rdfs:label "weiblich"@de ;
    skos:definition "Weiblich bezeichnet im Kontext des Repertorium Germanicum eine Geschlechtszuschreibung, die aus dem Vornamen oder aus grammatischen Merkmalen der Quelle (z. B. Pronomen) auf eine weibliche Person schließen lässt."@de .

:zukuenftig_vakant a :Pfruendenstatus_Besetzung,
        owl:NamedIndividual ;
    rdfs:label "zukünftig vakant"@de ;
    :stringInRG "vacat."@la ;
    skos:definition "Der antizipierte, noch nicht eingetretene unbesetzte Status der Pfründe."@de ;
    skos:editorialNote "In Anlehnung an bereits vakant gewordene Pfründen (vac.) beschreibt das PFA vacaturus, -a, -um (vacat.) Pfründen, die zum Zeitpunkt des Registereintrags noch besetzt waren, aber bei denen es Gründe gab, ein baldiges Freiwerden anzunehmen; hier wurden ebenfalls Vakanzgründe angegeben (s. Klasse Vakanzgrund)."@de ;
    skos:example "RG IV 00019: Adam Lubberti presb. Traiect. de par. eccl. s. Blasii in Delden Traiect. dioc. vacat. p. res. Johannis Mensonis, n. o. par. eccl. s. Stephani in Bornen d. dioc. 10 mai. 1420 S 142 62r."@la .

rdfs:label skos:definition "Diese Annotation Property dient der Vergabe der primären Bezeichnung einer Klasse oder Property und stellt den bevorzugten, menschenlesbaren Namen des jeweiligen Konzepts dar."@de .

skos:altLabel a owl:AnnotationProperty ;
    skos:definition "Diese Annotation Property dient der Vergabe alternativer Bezeichnungen für eine Klasse oder Property in derselben Sprache, während Bezeichnungen in unterschiedlichen Sprachen über separate rdfs:label (z. B. de, en, la) vergeben werden."@de .

skos:definition a owl:AnnotationProperty ;
    skos:definition "Diese Annotation Property dient der formalen inhaltlichen Definition einer Klasse oder Property und beschreibt deren Bedeutung und intendierte Verwendung."@de ;
    skos:editorialNote "Zur Angabe von Definitionen."@de .

skos:editorialNote a owl:AnnotationProperty ;
    skos:definition "Diese Annotation Property dient der Kommentierung von Klassen und Properties und ermöglicht die Aufnahme redaktioneller Hinweise, Erläuterungen oder Modellierungsentscheidungen, die nicht Teil der formalen Definition sind."@de .

skos:example a owl:AnnotationProperty ;
    skos:definition "Diese Annotation Property dient der Angabe von Beispielen aus dem RG, in denen eine bestimmte Klasse oder Property deutlich wird."@de .

:Archidiakonat a owl:Class ;
    rdfs:label "Archidiakonat"@de ;
    :stringInRG "archidiac."@la,
        "archidiacon."@la,
        "archidiaconat."@la ;
    :stringInRGX "archidiaconatus"@la ;
    rdfs:subClassOf :Ort ;
    skos:definition "Ein Archidiakonat ist ein kirchlicher Verwaltungsbezirk innerhalb einer Diözese, der einem Archidiakon unterstellt ist. Vgl. Archidiakon."@de ;
    skos:editorialNote "Ob eine Abkürzung die Verwaltungseinheit Archidiakonat oder das Amt des Archidiakons bezeichnet, muss kontextabhängig entschieden werden. Die Abkürzung archid. steht nur für das Amt."@de .

:Benediktiner a owl:Class ;
    rdfs:label "Benediktiner"@de ;
    :stringInRG "o. s. Ben."@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Benediktiner sind ein religiöser Orden. \"Der nach Benedikt von Nursia benannte Benediktinerorden war der wichtigste Orden des frühen und hohen Mittelalters. Das angelsächsische Mönchtum war bereits im 7./8. Jahrhundert benediktinisch geprägt, die Regula Benedicti (Benediktsregel) hatte jedoch keine Exklusivgeltung. Auch Klosterneugründungen außerhalb Großbritanniens lebten zunächst nach der Mischregeltradition. Anfang des 9. Jahrhunderts machten die karolingischen Herrscher die Regula Benedicti zur Norm des fränkischen Mönchtums – die karolingische Mönchsreform gilt als 'Geburtsstunde des benediktinischen Mönchtums'. Die Aachener Gesetzgebung von 816 machte die Benediktregel verpflichtend und trennte Mönche von Kanonikern. Das Klosterleben wird durch die Losung \"Ora et labora et lege\" (Bete und arbeite und lies) geprägt. Der Benediktinerorden hatte eine herausragende religiöse, politische, wirtschaftliche und kulturelle Bedeutung.\" (https://database.factgrid.de/wiki/Item:Q164266)"@de ;
    skos:example "RG IV 00028: Adelheidis Harwerin unica monialis mon. in Hofen o. s. Ben. Constant. dioc. de mon. in Wingarten dependentis de lic. exeundi et moram faciendi in civ. Constant. vel transeundi ad aliud mon. (fiat . quod transeat ad aliud mon. ) 23 oct. 1427 S 216 298r."@la .

:Bestaende_aus_Prato a owl:Class ;
    rdfs:label "Bestände aus Prato"@de ;
    rdfs:subClassOf :Kuriale_Ueberlieferungseinheit ;
    skos:definition "Bestände aus Prato ist ein Übergriff für kuriale Überlieferungseinheiten, die aktuell in Prato aufbewahrt werden."@de .

:Familiar a owl:Class ;
    rdfs:label "Familiar"@de ;
    :stringInRG "fam."@la ;
    rdfs:subClassOf :Funktion ;
    skos:definition "Ein Familiar ist eine Person, die zum engeren persönlichen Hof- oder Verwaltungsumfeld eines Bischofs oder des Papstes gehört."@de ;
    skos:editorialNote "Nicht zu den Familiaren zählen wir Fälle wie \"cap. ap. sed.\" oder \"script. litt. ap.\", da es sich bei ihnen zwar um Bedienstete der Kurie, nicht aber zwangsläufig um Familiare handelt."@de ;
    skos:example "RG III 00366: Bliczborius (Blisborius, Blozborius) Derslai de nob. gen., mag. in art., can. eccl. Gneznen. fit fam. 25 mai. 1410 L 145 164."@la .

:Grafschaft a owl:Class ;
    rdfs:label "Grafschaft"@de ;
    :stringInRGX "comitatus"@la ;
    rdfs:subClassOf :Ort ;
    skos:definition "Eine Grafschaft ist ein Herrschaftsgebiet unter der Herrschaft eines Grafen, das in der Regel kleiner als ein Herzogtum ist."@de ;
    skos:example "RG V 00031: quond. Adolphus [de Marka] ep. Leod. et capit. eccl. Leod., confirmantes arbitrium inter certas progenies civit. Leod., comitatus Lossen. et ducatus de Bulloren conf. p. Carolum IV. et Sigismundum R.I. et ultimo p. Fredericum R.R., deputatis desup. exec. p. Martinum V. fit mentio 30. sept. 1444 S 399 299vss."@la .

:Kaiserin a owl:Class ;
    rdfs:label "Kaiserin"@de ;
    :stringInRGX "imperatrix"@la ;
    rdfs:subClassOf :Herrschaftstraeger ;
    skos:definition "Eine Kaiserin ist eine Frau, die entweder selbst kaiserliche Herrschaft ausübt oder den kaiserlichen Titel als Gemahlin eines Kaisers trägt."@de .

:Korrektur-_Lesung_einer_Bulle a owl:Class ;
    rdfs:label "(Korrektur-) Lesung einer Bulle"@de,
        "lectio bulle"@la ;
    :stringInRG "l. b."@la ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Die (Korrektur-)Lesung einer Bulle bezeichnet den Vorgang der Verlesung der Bulle bzw. der Bezahlung der Siegeltaxe. Dies ist in den Taxregistern festgehalten worden. In RG-online ist dafür die Abkürzung „T“ verwendet worden, aber nicht für alle Bände. Heute würde man nicht mehr eigens „l. b.“ angeben, sondern gleich nach dem Regest den Verweis auf den Fundort angeben."@de .

:Non-Obstanz a owl:Class ;
    rdfs:label "Non-Obstanz"@de ;
    :stringInRG "n. o."@la ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Eine Non-Obstanz ist eine Klausel, durch die entgegenstehende Regelungen oder Tatsachen für den betreffenden Rechtsakt außer Kraft gesetzt oder als unbeachtlich erklärt werden."@de ;
    skos:example "RG IV 00014: Adam Foyllen (Folen) de Yrmetrode de conf. par. eccl. in Wiilre Trever. dioc. vac. p. o. Sifridi de Westerburg, n. o. can. et preb. Trever. c. cantor. 30 apr. 1425 S 183 85r."@la .

:Paepstliche_Kurie a owl:Class ;
    rdfs:label "Päpstliche Kurie"@de ;
    :stringInRG "cur."@la ;
    :stringInRGX "curia"@la ;
    rdfs:subClassOf :Kurie ;
    skos:definition "Die Päpstliche Kurie bezeichnet die zentrale Verwaltungs- und Gerichtsorganisation des Papstes, die ihn bei der Leitung der Kirche, der Rechtsprechung und der Ausübung von Gnaden- und Verwaltungsakten unterstützt."@de ;
    skos:example "RG IV 00013: Adam Fleszer primissarius in Kuinspach Spiren. dioc. recip. subdiacon. in curia 23 febr. 1426 F 1 16r."@la .

:Paepstliche_Littera a owl:Class ;
    rdfs:label "Päpstliche Littera"@de ;
    :stringInRG "litt."@la ;
    :stringInRGX "littera"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Das Schriftstück, das einem Petenten ausgehändigt wird, nachdem die Supplik bewilligt worden ist, vgl. Gnadenerweise (littera declaratoria, testimonialis, conservatoria etc.)."@de ;
    skos:example "RG II 01102: […] cass. litteras de translatione eccl. Verden. ad op. Lunenburg. et ad par. eccl. s. Johannis in op. Lunenburg. […]"@la,
        "RG II 05006: […] cass. litt. de restit. Johannis in vicar. par. eccl. s. Viti […]"@la .

:Patrozinium a owl:Class ;
    rdfs:label "Patrozinium"@de ;
    :stringInRGX "s. Catherine"@la ;
    skos:definition "Ein Patrozinium ist die dauerhafte Weihe einer Kirche an einen Patron, meist einen Heiligen, daneben auch an Glaubensgeheimnisse, das Heilige Kreuz oder ähnliche tituli. Vgl. Alois Schröer, „Patron, Patronin, Patrozinium“, in: LThK, 3. Aufl., Bd. 7, Sp. 1478–1480."@de ;
    skos:example "s. Catherine: RG VI 00051: Adrianus de Vinea cap. ad alt. s. Catherine in par. eccl. de Baerderwiic Leod. dioc. disp. recip. benef. eccles. n. o. def. nat. ( s. s.) ac d. capn. (4 m. arg. ) 9. ian. 1453 L 492 151vs."@la .

:Pfarrvikar a owl:Class ;
    rdfs:label "Pfarrvikar"@de,
        "vicarius"@la ;
    :stringInRG "vic. par. eccl."@la ;
    rdfs:subClassOf :Pfarrkirchenamt ;
    skos:definition "Ein Pfarrvikar ist ein Geistlicher, der einen für eine Pfarrei zuständigen Priester als Vertreter oder Gehilfe unterstützt, vertritt oder ersetzt. Pfarrvikare sind seit dem 12. Jahrhundert belegt und konnten insbesondere bei nicht residenzpflichtigen, überlasteten oder nicht zum Priester geweihten Pfarrern eingesetzt werden. Vgl. M.-L. Heckmann, „Vikar, -iat“, in: LexMA 8, Sp. 1663–1664."@de ;
    skos:editorialNote "Die Abkürzung vic. ist kontextabhängig zu prüfen, da sie allein oder in Kombinationen auch für andere Ämter stehen kann und nicht zwingend den Pfarrvikar bezeichnet."@de ;
    skos:example "RG IV 00007: Achacius de Tierna vic. par. eccl. s. Stephani in Kuchpergh supra Wragam Patav. dioc. prov. si neutri de can. et preb. Patav. vac. p. o. Symonis Sigenhaimer sup. quib. litig. contra Johannem de Hamelburgh presb. coram Johanne Sindra officiali Patav. 29 apr. 1423 L 235 105v."@la .

:Pfruendenschaetzwert a owl:Class ;
    rdfs:label "Pfründenschätzwert"@de ;
    rdfs:subClassOf :Geldsumme ;
    skos:definition "Der Pfründenschätzwert ist die geschätzte Höhe eines Jahreseinkommen der jeweiligen Pfründe."@de ;
    skos:editorialNote "Im RG steht der Pfründenschätzwert in Klammern hinter der Pfründe."@de ;
    skos:example "de prepos. et can. et preb. eccl. Quinqueecclesien. (300 fl. ): Albertus de Hangach Albertus de Hangach (Hangnach, Hangas) de nob. gen., prothonot. cancellariae regis Hungarie de prepos. et can. et preb. eccl. Quinqueecclesien. (300 fl. ) vac. p.o. cuiusdam Gregorii; n.o. beneff. Agrien. [MHI II 859, p. 226] 30. iun. 45 S 406 177r, L 424 18r, de prorog. exped. litt. [MHI II 876, p. 230] 27. nov. 45 S 408 263v, solv. 60 fl. pro parte ann. p.m. mag. Thadei de Tervisio 29. ian. 46 IE 412 47r, IE 413 47r, Q 1122 25r, solv. 70 fl. pro compositione residui ann. p.m. Clementis de Gara (Gera) 27. sept. 1446 IE 412 78v, IE 413 78v, Q 1122 66v."@la .

:Pfruendentausch a owl:Class ;
    rdfs:label "Pfründentausch"@de,
        "permutatio"@la ;
    :stringInRG "perm."@la ;
    :stringInRGX "permutandi beneficia"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand,
        :Ereignis ;
    skos:definition "Ein Pfründentausch (permutatio) ist ein Ereignis, bei dem zwei oder mehr Personen ihre kirchlichen Pfründen miteinander tauschen."@de ;
    skos:example "RG I 01101: […] lic. permutandi beneficia resignandique […]"@la,
        "RG II 03800: […] m. cass. perm. fact. cogente Wigando de Assenheim cler. Magunt. […]"@la .

:Quittung a owl:Class ;
    rdfs:label "Quittung"@de ;
    :stringInRG "quitt."@la ;
    :stringInRGX "quittantia"@la,
        "quittatio"@la ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Eine Quittung ist ein schriftlicher Nachweis über den Empfang einer geleisteten Zahlung."@de ;
    skos:editorialNote """Jede Quittung XY hat demnach die property "refers to" mit der Range "Geldzahlung YZ".

Für welche Geldzahlungen sind im RG II Quittungen nachweisbar (n (quitt*) = 32)?

1. Quittung für geleistete Annatenzahlung
RG II 00006: Ancius de Lenigo can. Trident. quitt. ann. 12 mai. 1389 DC 1 82v.
RG II 00008: Andreas Symonis can. Warm. quitt. ann. sol. p. m. mag. Johannis Namislaw script. 27 apr. 1389 DC 1 82.
RG II 00050: Florius de Eno can. Trident. quitt. ann. 12 mai. 1389 DC 1 82v.
RG II 00125: Johannes de Fundo can. Trident. quitt. ann. 12 mai. 1389 DC 1 82v.
RG II 00142: Johannes Prute vic. in eccl. s. Blasii in Bruns[wig] Hildesem. dioc. quitt. ann. sol. p. m. Nicolai Kule can. Camin. 20 apr. 1389 DC 1 80v.
RG II 00165: Ludovicus Tacher can. ac prep. Tarbat. quitt. ann. sol. p. m. Sifridi Tacher 18 iun. 1389 DC 1 98.
RG II 00213: Sifridus de Lapide rect. par. eccl. in Brunspergh Warm. dioc. quitt. ann. sol. p. m. Wilhelmi de Bibrach can. Herbip. 31 ian. 1389 DC 1 36v.
RG II 00219: Suederus de Cruce cler. thesaurarie rect. par. eccl. de Capella Traiect. dioc. quitt. ann. 11 iun. 1389 DC 1 114.
RG II 00589: Arnoldus Ergestein dec. Warm. quitt. ann. sol. p. m. mag. Johannis Namslaw can. Wratislav. script. 1 iun. 1390 DC 1 184v.
RG II 00782: Bertoldus Awer (Auer, Albeyer) servitor in palat. ap. rect. par. eccl. in Haus Saltzeburg. dioc. quitt. de fructibus primi anni 30 mart. 1394 V 314 214v.
RG II 01914: Fredericus Rese cler. Magunt. in palat. in officio foliarie serviens rect. par. eccl. s. Laurentii Erford. Magunt. dioc.: quitt. de fructibus primi anni 30 mart. 1394 V 314 214.
RG II 03681: Johannes Barnschern (Barrnchern) can. mon. Viennen. o. s. Aug. precept. dom. s. Antonii ac rect. eccl. s. Martini op. in Memmgen August. dioc.: quitt. pro annatis p. m. Frederici Deys pleb. par. eccl. in Ebs Salzeburg. dioc. solutis 17 iun. 1393 V 314 107.
RG II 03977: Johannes de Dulmen mag. in art. cap. decr. doct. aud. quitt. annate pro can. et preb. Camin. et capella s. Johannis e. m. Colberg. Camin. dioc. 27 mai. 1390 DC 1 192v.
RG II 03995: Johannes Ehinger prep. eccl. s. Petri Imbriac. Constant. dioc. quitt. ann. 11 aug. 1390 DC 1 199v.
RG II 04067: Johannes Flonheim rect. par. eccl. in Ehenheim superiori Argent. dioc. quitt. ann. p. m. Johannis Stouffer cler. Argent. solute 24 dec. 1389 DC 1 134.
RG II 05849: Nicolaus de Glywitz mag. script. abbrev. fam. olim. rect. par. eccl. in Thurow Wratislav. dioc.: quitt. annate 15 febr. 1391 DC 1 254.
RG II 06067: Nicolaus Sump vic. in eccl. Warm. quitt. annate sol. p. m. Gherike Bruder laic. Warm. 24 oct. 1390 DC 1 222v.

2. Lizenz für das Ausstellen von Quittung für die von Kollektoren erhaltenen Geldzahlungen
RG II 00034: Castrucius Sagine Antonius de Podio Martinus Gumtorini civ. et merc. Lucan. lic. quitt. pro pecuniis a collect. etc. in Alamania Boemia etc. receptis 19 aug. 1387 V 311 85.

3. Quittungen für Testamentszahlungen?
RG II 01620: Engelbertus de Elze can. eccl. s. Martini Embric. Traiect. dioc. quitt. summae sol. ab E. executore testamenti quond. Conradi de Embrica 22 sept. 1390 DC 1 200v.
RG II 08773: Busso Rathenow presb. de Berlin bac. in decr. Brandenburg. dioc. nunt. quitt. pro 280 ducatis de legato ratione testamenti quond. Rotheri de Balhorn not. pape solutis 6 dec. 1413 V 338 92v. quitt. pro residuo pec. Rotheri not. et refer. 15 mart. 1415 V 338 119.

4. Andere Quittungen
RG II 00120: Johannes et Conradus de Chuna (Cuma) merc. in opido Nuremberg Bamberg. dioc. commorantes quitt. pro 6000 fl. quos Franciscus de Medicis de Florentia merc. Lito ep. Imolen. thesaur. p. litteras Ludovici de Avenant de Ferraria campsoris ratione cambii p. ipsos facti c. Pavone ep. Polingnian. collect. in Alamannia et Boemia solvit. 10 nov. 1380 V 310 82 et 83.
RG II 00189: Paulus Stangil et Conradus Scuchultz merc. Wratislav. quitt. pro 2000 fl. quos Franciscus de Medicis merc. Rom. solvit pro ipsis ad ordinationem Thome ep. Tricaricen. in Alamannie et Polonie partibus. collect. 12 mart. 1382 V 310 202.
RG II 01450: Dobrogostius ep. Poznan. in regno Polonie collect. quitt. de summa p. m. Pauli Nepronis archipresb. eccl. s. Marie Cracov. sol. 28 febr. 1389 DC 1 156. quitt. de summa in camera pape recipiente Attenasio cubiculario manualiter soluta 22 apr. 1389 DC 1165.
RG II 01534: Eckardus Eckardi de Chienberg can. Ratisbon. succollect. in dioc. Patav. quitt. pro 100 fl. camere assign. 1 dec. 1390 V 312 273v.
RG II 03735: Johannes Bomhower rect. par. eccl. in Parleberghe Havelberg. dioc. quitt. pro fruct. p. eum de d. eccl, male perceptis 23 mart. 1390 DC 1 162v.
RG II 05384: Ludolfus Stepne prep. mon. s. Bartholomei prope m. Hildesem. succollect. in civ. et dioc. Hildesem. quitt. pro 800 fl. p. m. Philippi de Bernardis can. basilice principis ap. de urbe solutis 16 febr. 1394 V 314 200v.
RG II 05789: Nicolaus ep. Culm. den. s. Petri in civ. et dioc. Culm. ac part. Pomezanie collect.: quitt. pro 400 fl. p. m. Jacobi Nicolai Currificis presb. Culm. sol. 1 iul. 1393 V 314 127.
RG II 07251: Thomas Nicolai de Paulow rect. par. eccl. in Furstenwalde Lubuc. dioc. constit. thesaur. in Alamanie et Boemie et aliis partibus, cum Pavo ep. Tropien. nuntius non habeat recip. et quitt. potestatem 14 dec. 1390 V 312 280v.
RG II 07452: Wennemarus domorum hosp. b. Marie Theuton. in Jerusalem in partibus Livonie mag. quitt. pro 5000 fl. de reditibus mense aep. Rigen. post transl. Johannis aep. ad patriarchatum Alexandrin. camere ap. reservatis p. m. Wolmari Hafekesford domic. Rigen. solutis 26 mart. 1394 V 314 222v. quitt. pro 7000 fl. de d. reditibus p. m. Landi de Moriconibus civ. Lucan. campsoris solutis 26 mart. 1394 V 314 223v."""@de ;
    skos:example "RG II 00006: Ancius de Lenigo can. Trident. quitt. ann. 12 mai. 1389 DC 1 82v."@la,
        "RG III 02058: Thomasius de Montecaluo civ. Bonon. fam. quitt. de 100 fl. ratione missionis ad imperatorem de mense iun. 13, quos a Loysio de Prato, qui eos a Stephano ep. Vulter. receperat, assec. est 21 mai. 1414 DC 3 8."@la,
        "RG IV 00166: Albertus (de Buchenaw) abb. mon. Hersfelden. o. s. Ben. Magunt. dioc. solv. pro sigillo quitt. etc. 3 fl. apr. 1421 SM 1 77r."@la .

:Rechtsstatus a owl:Class ;
    rdfs:label "Rechtsstatus"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Rechtsstatus bezeichnet eine Klasse zur Einordnung besonderer rechtlicher Stellung oder Privilegierung von Personen oder Institutionen."@de .

:Regest a owl:Class ;
    rdfs:label "Regest"@de ;
    rdfs:subClassOf :RG-Strukturelement ;
    skos:definition "Als Regesten im weiteren Sinne werden alle Einträge im Repertorium Germanicum bezeichnet, auch wenn sie keinen rechtsrelevanten Inhalte zusammenfassen. Im engeren Sinne sind sie Bestandteile (Untereinträge) der sogenannten Petentenviten. In den Regesten finden sich sowohl zentrale als auch nachgeordnete Ereignisse (vgl. Object Properties: \"ist zentrales Ereignis in\" und \"ist nachgeordnetes Ereignis in\")."@de .

:Reise a owl:Class ;
    rdfs:label "Reise"@de ;
    :stringInRG "litt. passus"@la ;
    :stringInRGX "salvus conductus"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition """littera passus/salvus conductus: 

"The concession of this letter of safe-conduct to move around the papal territories implied that the beneficiary was or had to travel to the Roman Curia, settled in Rome, Bologna or Florence. The most of the people that were favoured with this document had to accomplish a diplomatic mission." (englisches Abstract des Papers: Albert Cassanyes Roig, Idas y venidas por el Mediterráneo: Enviados hispánicos en la curia romana durante el pontificado de Eugenio IV (1431-1447), in: CAURIENSIA, Vol. XVIII (2023), S. 81-100)."""@la ;
    skos:example "RG V 00185: […] fam. pape litt. passus pro eundo de Ferraria Constantiam et redeundo […]"@la,
        "RG V 00353: […] salvus conductus c. 3 fam. […]"@la .

:Resignation a owl:Class ;
    rdfs:label "Resignation"@de ;
    :stringInRG "dim."@la,
        "res."@la,
        "resig."@la,
        "resign."@la ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Eine Resignation ist ein Ereignis, bei dem eine Person auf eine Pfründe oder einen Rechtsanspruch verzichtet."@de ;
    skos:editorialNote "Die Abkürzung res. kann im RG sowohl für resignatio als auch für reservatio stehen und muss daher kontextabhängig aufgelöst werden"@de ;
    skos:example "RG III 00034: Euerhardus Lupi mag., can. eccl. b. Marie ad Gradus Colon., script. litt. ap. de resign. benef. 18 nov. 1409 Ind. 323 105v."@la,
        "RG V 00081: Albanus Seyfricstorffer de surrog. ad iur. Jacobi Smid ( resig. ) […]"@la .

:Stadt a owl:Class ;
    rdfs:label "Stadt"@de ;
    :stringInRG "op."@la,
        "opid."@la,
        "opp."@la ;
    :stringInRGX "civitas"@la,
        "opidum"@la,
        "oppidum"@la ;
    rdfs:subClassOf :Ort ;
    skos:definition "Eine Stadt ist eine rechtlich abgegrenzte Siedlung mit eigener Bürgergemeinde, regelmäßigem Marktbetrieb, besonderem Gerichtsbezirk und bevorzugter Stellung bei öffentlichen Lasten. Um 1320 gab es in Deutschland nahezu 4000 Städte, darunter etwa 50 Großstädte mit mehr als 5000 Einwohnern, etwa 200 Mittelstädte mit 2000 bis 5000 Einwohnern und überwiegend Kleinstädte. Vgl. Pitz, „Stadt“, in: LexMA 7, Sp. 2176–2178"@de ;
    skos:editorialNote "Die Abkürzung opid. kann sowohl eine Stadt als auch einen Stadtbewohner bezeichnen."@de ;
    skos:example "RG IV 00004: Abraham de Monaco iudeus in op. Ingelstad Eistet. dioc. relaxatur iuramentum solvendi certam summam extortum p. Swiggerum de Gundelfingen iun. armig. Frising. dioc. 27 nov. 1420 L 212 21r."@la .

:Tod a owl:Class ;
    rdfs:label "Tod"@de ;
    :stringInRG "o."@la,
        "ob."@la,
        "quondam"@la ;
    :stringInRGX "defunctus"@la,
        "mori"@la,
        "obitus"@la ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Ein Tod ist ein Ereignis, das das Sterben einer Person bezeichnet und im RG nicht als festes biographisches Ereignis, sondern als terminus ante quem für ihren Lebensstatus erfasst wird."@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E69_Death> ;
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

:Universitaet_Prag a :Universitaet,
        owl:NamedIndividual ;
    rdfs:label "Universität_Prag"@de ;
    :stringInRG "univ. studii Prag."@la ;
    skos:example "RG 3/307: Augustinus de Nisa laicus Wratislav. dioc. olim scol. de univ. studii Prag. ( procur. mag. Petrus Fride, mag. Johannes Waldeck) m. exec. contra Hannusium bar. de Lippa Prag. dioc. ( procur. mag. Cunczo de Zwola, mag. Hartungus Molitoris) de certa summa aurei, que ab eo Clementi de Nissa laic. Wratislav. dioc. debita, deinde donatione, que dicitur inter vivos, ad d. Augustinum cessa erat 12 iul. 1412 L 163 163."@la .

:Waechter a owl:Class ;
    rdfs:label "Wächter"@de,
        "custos"@la ;
    :stringInRGX "custos"@la ;
    rdfs:subClassOf :Dienst-_Schutz-_und_Aufsichtsaemter ;
    skos:definition "Ein Wächter ist eine Person, die mit der Aufsicht, Sicherung oder Bewachung eines bestimmten Ortes, Bereichs oder Zugangs betraut ist."@de ;
    skos:editorialNote "Verwechslungsgefahr besteht mit Kustos im Kloster und Thesaurar im Stift."@de ;
    skos:example "RG IV 02166: Conradus Theotonicus custos porte populi Urbis assig. pecunia 20 aug. 1424 JE 381 159r."@la,
        "RG IV 09527: Johannes Teotonicus (Theotonicus) fam. custos papagalli recip. pecuniam 4 oct. 1421 IE 379 160."@la .

:Weiheempfang a owl:Class ;
    rdfs:label "Weiheempfang"@de ;
    :stringInRG "recip. consecr."@la,
        "recip. diacon."@la,
        "recip. presb."@la,
        "recip. presbit."@la,
        "recip. subdiacon."@la ;
    :stringInRGX "ordinatio"@la ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Ein Weihempfang ist ein Ereignis, bei dem eine Person durch Ordination in einen klerikalen ordo aufgenommen wird und die geistliche Befähigung zur Verrichtung der mit dem jeweiligen Weihegrad verbundenen Funktionen erhält. Die Ordination erfolgt durch einen legitimen kirchlichen Oberen, in der Regel einen Bischof, und setzt nach kirchlichem Recht die Prüfung der Eignung des Kandidaten, insbesondere Alter, persönliche und charakterliche Eignung, fehlende Weihehindernisse und notwendige Kenntnisse, sowie die Beachtung geregelter Weihefristen und Weihetage voraus. Vgl. LexMA 8, Sp. 2104–2106."@de ;
    skos:example "RG IV 00013: Adam Fleszer primissarius in Kuinspach Spiren. dioc. recip. subdiacon. in curia 23 febr. 1426 F 1 16r."@la,
        "RG IV 02123: [… ] de absol. quia se fecit promoveri sine lic. ordinarii et titulo […]"@la,
        "RG VI 00256: Antonius (de Goppo) dec. eccl. Tergest. conc. recip. consecr. 7. mart. 51 L 461 111vs, l.b. mart. 1451 T 7 113v."@la,
        "RG VII 00017: Adolphus de Hamel ( al. Curre) cler. Osnaburg. dioc., Jacobi ep. Perusin. cap. de prom. in cur. 7 febr. 1458 S 506 165v."@la,
        "confirmatio ordinationum: RG IV 00094: Albertus dux Austrie de conf. ordinationum sup. domo o. fr. herem. s. A. Wien. Patav. dioc.; rem. plen. 18 aug. 1421 S 154 3r, conf. ordinationum L 213 293v."@la .

:Weltliche_Institution a owl:Class ;
    rdfs:label "Weltliche Institution"@de ;
    rdfs:subClassOf :Institution ;
    skos:definition "Eine weltliche Institution ist eine Institution innerhalb des heiligen Römischen Reiches, die einem politisch-administrativen Zweck dient."@de .

:Zahlungsverpflichtung a owl:Class ;
    rdfs:label "Zahlungsverpflichtung"@de,
        "obligatio"@la ;
    :stringInRG "o.s.a."@la,
        "obl."@la,
        "oblig."@la,
        "oblig. sup. ann."@la,
        "oblig. sup. annat."@la ;
    rdfs:subClassOf :Ereignis ;
    skos:altLabel "payment_obligation"@en ;
    skos:definition "Eine Zahlungsverpflichtung (obligatio) ist ein Ereignis, bei dem sich der Empfänger einer Pfründe oder ein Obligationsbeauftragter an der Kurie zur Zahlung von Annaten oder Servitien verpflichtet. Sie ist Voraussetzung für den Erhalt der Pfründe und von der tatsächlichen späteren Zahlung (solutio) zu unterscheiden."@de ;
    skos:example "RG IV 00014: Adam Foyllen (Folen) de Yrmetrode oblig. sup. annat. ( p. mag. Henricum Erkel d. Hesse cant. eccl. s. Petri Magunt. ) par. eccl. in Wiilre Trever. dioc. vac. p. o. Sifridi de Westerburch 5 iun. 1426 A 2 166r."@la .

:gratis a owl:Class ;
    rdfs:label "gratis"@de ;
    :stringInRG "exped. gratis"@la,
        "gratis"@la,
        "gratis pro deo"@la ;
    :stringInRGX "pauper cler."@la ;
    rdfs:subClassOf :Expeditionsmodalitaet ;
    skos:definition "Gratis bezeichnet die kostenlose Expedition einer päpstlichen Urkunde für einen Petenten, der nach kanzleitechnischem Verständnis als arm gilt oder aufgrund eines kurialen Familiarstatus von Expeditionskosten befreit ist. Vgl. Frenz, Papstdiplomatik."@de ;
    skos:editorialNote "Arme haben Anspruch auf gratis pro deo, wenn sie ihre Bitte persönlich an der Kurie vortragen und ihre Armut, gegebenenfalls durch Eid, nachweisen. „Armut“ meint dabei nicht zwingend persönliche Bedürftigkeit oder Mittellosigkeit, sondern kann auch das Fehlen einer Pfründe bezeichnen; auch Bettelorden gelten in diesem Sinn als arm. Die Selbstbezeichnung pauper wird auch ohne expliziten gratis-Vermerk als Hinweis auf eine kostenlose Expedition der Urkunde verstanden."@de ;
    skos:example "RG I 00057: Albertus Kothmanni (Kochmanni) pauper cler. Constant. dioc. de par. eccl. in Wachkingen Constant. dioc. S 54 111."@la,
        "RG V 04108: […]( exped. gratis pro fam. vicecancellarii […]"@la,
        "RG VII 01100: […] gratis exped., fiat si est pauper […]"@la .

:hat_Gegenstand a owl:ObjectProperty ;
    rdfs:label "hat Gegenstand"@de,
        "has subject"@en ;
    rdfs:domain owl:Thing ;
    rdfs:range owl:Thing ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property spezifiziert den thematischen oder inhaltlichen Fokus einer Klasseninstanz, ohne eine weitergehende oder spezifische Festlegung der Art der Beziehung vorzunehmen."@de ;
    skos:example "Gnadenerweis vom Typ Absolution hat ein Gewaltdelikt zum Gegenstand."@de .

:hat_Prozessvorsteher a owl:ObjectProperty ;
    rdfs:label "hat Prozessvorsteher"@de,
        "had presiding authority"@en ;
    ns1:inverseOf "nimmt teil als Prozessvorsteher"@la ;
    :stringInRG "iudex"@la,
        "officialis"@la ;
    rdfs:domain :Gerichtsprozess ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Prozessbeteiligten ;
    skos:definition "Diese Property verbindet eine Instanz der Activity Gerichtsprozess mit einer Person, die in einem Gerichtsprozess als Richter auftritt."@de ;
    skos:editorialNote """Die sperrige Bezeichnung "Prozessvorsteher" (statt eingängiger "Richter") ist dem Umstand geschuldet, dass nicht nur amtliche "Richter" (vgl. WeltlichesAmt) als Richter auftreten, sondern auch der "Offizial", "Delegierter Richter" o.ä.

Der Prozessvorsteher wird oft über ein Präpositionalobjekt mit "coram + Name des Richters" angegeben."""@de ;
    skos:example "RG IV 00007: […] sup. quib. litig. contra Johannem de Hamelburgh presb. coram Johanne Sindra officiali Patav. 29 apr. 1423 L 235 105v."@la,
        "RG V 01395: [...] iudex in lite sup. benef. Leod. dioc. […]"@la .

:ist_Teil_von_Ueberlieferungseinheit a owl:ObjectProperty ;
    rdfs:label "ist Teil von Überlieferungseinheit"@de ;
    rdfs:domain :Kuriale_Ueberlieferungseinheit ;
    rdfs:range :Kuriale_Ueberlieferungseinheit ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Eine Property, um die Beziehung zwischen Instanzen von \"Kuriale Überlieferungseinheit\" zu definieren."@de .

xsd:date a rdfs:Datatype ;
    rdfs:label "xsd:date"@de .

:Ablassart a owl:Class ;
    rdfs:label "Ablassart"@de ;
    skos:definition "Eine Ablassart ist die Ausprägung eines Ablasses danach, ob er vollständig oder teilweise gewährt wird."@de .

:Altar_Objekt a owl:Class ;
    rdfs:label "Altar Objekt"@de ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Ein Altar ist ein liturgisch bestimmtes sakrales Objekt, das als Ort der Eucharistiefeier, des Opfers oder anderer kultischer Handlungen dient und entweder fest in einem Kirchenraum eingerichtet oder als tragbares Altargerät ausgeführt sein kann."@de .

:Anwesenheitsstatus a owl:Class ;
    rdfs:label "Anwesenheitsstatus"@de ;
    skos:definition "Ein Anwesenheitsstatus ist eine Angabe dazu, ob eine Person zu einem bestimmten Zeitpunkt oder in einem bestimmten Zusammenhang persönlich an einem Ort anwesend war."@de ;
    skos:editorialNote "Die Klasse dient insbesondere dazu, Fälle auszuzeichnen, in denen ausdrücklich gesagt wird, dass sich eine Person persönlich an der Kurie aufgehalten hat."@de .

:Augustinerchorherren a owl:Class ;
    rdfs:label "Augustinerchorherren"@de ;
    :stringInRG "o. s. Aug."@la,
        "o. s. Aug. can. reg."@la ;
    rdfs:subClassOf :Orden ;
    skos:definition "Die Augustinerchorherren sind ein religiöser Orden. \"Bei den Augustinerchorherren handelt es sich um regulierte Chorherren, die im 11./12. Jahrhundert die augustinische Regel annahmen und sich zu einem Leben in Gemeinschaft verpflichteten, das von priesterlichem Dienst, Askese, Keuschheit und Armut geprägt war. Eine der wichtigsten Aufgaben der Augustinerchorherren war die Seelsorge. Die Reformbewegung der Kanoniker breitete sich schnell in ganz Europa aus und entwickelte sich bis zum Zeitalter der Reformation zu einem der kulturell bedeutendsten und größten Orden. Fast alle Stifte nahmen auch Laienbrüder (Konversen) auf. Frauenklöster entstanden in enger Anbindung an die Männerklöster, vielfach wurden die Häuser als Doppelklöster gegründet. Häufig schlossen sie sich zu Kongregationen zusammen, wie etwa die Windesheimer Kongregation, die Chorherren vom Hl. Grabe in Jerusalem, die Kreuzherren, die Antoniter und viele mehr. Die Säkularisation bedeutete für den Orden den nahezu vollständigen Niedergang.\" (https://database.factgrid.de/wiki/Item:Q172927)"@de .

:Bestaende_aus_Dublin a owl:Class ;
    rdfs:label "Bestände aus Dublin"@de ;
    rdfs:subClassOf :Kuriale_Ueberlieferungseinheit ;
    skos:definition "Bestände aus Dublin ist ein Übergriff für kuriale Überlieferungseinheiten, die aktuell in Dublin aufbewahrt werden."@de .

:Dienst-_Schutz-_und_Aufsichtsaemter a owl:Class ;
    rdfs:label "Dienst-, Schutz- und Aufsichtsämter"@de ;
    rdfs:subClassOf :Weltliches_Amt ;
    skos:definition "Dienst-, Schutz- und Aufsichtsämter sind weltliche Ämter, die Aufgaben der persönlichen Unterstützung, Bewachung, Sicherung oder Aufsicht innerhalb eines herrschaftlichen, städtischen oder institutionellen Kontextes wahrnehmen."@de .

:Einkuenfte a owl:Class ;
    rdfs:label "Einkünfte"@de ;
    :stringInRG "fruct."@la,
        "red."@la,
        "redd."@la ;
    :stringInRGX "fructus"@la,
        "redditus"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition """fructus, redditus, precaria? 

"Die Bischöfe selber verliehen seit dem 5. Jahrhundert in Form von Prekarien Grundstücke an die Geistlichen zum Zweck ihres Unterhaltes" (Sägmüller, Kirchenrecht I, 1914, S. 276)"""@de ;
    skos:example """reservatio:

RG IV 01034: […] de reserv. fruct. par. eccl. in Stilfs Brixin. dioc. pro suffraganeo Brixin. […]"""@la .

:Familienname a owl:Class ;
    rdfs:label "Familienname"@de ;
    rdfs:subClassOf :Name ;
    skos:definition "Ein Familienname ist ein vererbbarer oder familienbezogener Name, der eine Person einer Familie, Abstammungsgruppe oder einem Haushalt zuordnet und sie zusammen mit dem Vornamen näher identifiziert."@de .

:Gottesdienst a owl:Class ;
    rdfs:label "Gottesdienst"@de ;
    :stringInRGX "celebrare"@la,
        "celebrare div. off."@la,
        "div. off. celebrare"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Gottesdienst bezeichnet eine Vielzahl von religiösen Handlungen, insbesondere das Beten des Stundengebets und das Feiern der heiligen Messe."@de ;
    skos:example "RG IV 00278: Aldendorff opidani Magunt. dioc.: lic. celebrandi in par. eccl. in Zoden e. m. d. op. A. durante interdicto lato in d. op. ratione questionis inter Osannam abbam., Cristinam priorissam etc. mon. s. Katherine e. m. loci Isenacen. o. Cist. et Johannem Cratz cler. sup. par. eccl. d. op. A. 3 ian. 1421 L 212 37v."@la .

:Gruendung a owl:Class ;
    rdfs:label "Gründung"@de ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Gründung bezeichnet im Kontext des Repertorium Germanicum den Vorgang der erstmaligen rechtlichen oder institutionellen Errichtung einer Einrichtung, der in der Regel der Genehmigung oder Bestätigung durch eine zuständige Autorität bedarf."@de .

:Insignien a owl:Class ;
    rdfs:label "Insignien"@de ;
    :stringInRG "insign."@la ;
    :stringInRGX "insignia"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "\"[Insignien sind] (legitimierende) Kennzeichen einer weltl. oder geistl. →Würde, einer verliehenen oder ererbten Machtposition, eines (z. B. herrscherl.-staatl., fsl., landständ., städt., universitären) →Amtes oder eines herausgehobenen \"ständ.\" Ranges (→Adel, →Rittertum, →Lehen, -swesen). […]\" (in: LexMA  5, Sp. 449-450)."@de .

:Kaiser a owl:Class ;
    rdfs:label "Kaiser"@de ;
    :stringInRG "imper."@la ;
    :stringInRGX "imperator"@la ;
    rdfs:subClassOf :Herrschaftstraeger ;
    skos:definition "Ein Kaiser ist ein weltlicher Herrscher mit universalem oder überköniglichem Herrschaftsanspruch in der Tradition des römischen Imperiums. Im mittelalterlichen Westen wurde das Kaisertum nach dem Ende des weströmischen Kaisertums 476 mit der Krönung Karls des Großen durch Papst Leo III. im Jahr 800 erneuert; seit Otto I. war es untrennbar mit dem deutschen Königtum und später mit der Trias Deutschland, Italien und Burgund verbunden. Vgl. H.-W. Goetz, „Kaiser, Kaisertum“, in: LexMA 5, Sp. 851–853."@de ;
    skos:example "RG III 00272: Anthonius card. de Challant et Franciscus card. Florentin. legati ad partes Alamannie vel ad loca, ubi imperator sit reperiundus, destin. recedunt de Florentia 6 sept. 1413 056 A 5v."@la .

:Kammer_zahlt_Geld_an_Person a owl:Class ;
    rdfs:label "Kammer zahlt Geld an Person"@de ;
    rdfs:subClassOf :Geldzahlung ;
    skos:definition "Kammer zahlt Geld an Person bezeichnet im Kontext der Zahlungsanlässe einen Vorgang, bei dem die päpstliche Kammer stellvertretend für den Papst einem namentlich genannten Petenten Geld zuweist oder auszahlt (assignatio, receptio), wobei Kammer und Papst in der Quelle häufig nur implizit erscheinen."@de .

:Kaplan a owl:Class ;
    rdfs:label "Kaplan"@de ;
    :stringInRG "cap."@la,
        "capellan."@la ;
    :stringInRGX "capellanus"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Kaplan (capellanus, clericus de capella) ist ein Geistlicher, der ursprünglich als Hofgeistlicher an eine Kapelle und in einer Art vasallitischer Bindung an einen Herrn gebunden war, etwa an einen König, Herzog, Bischof oder Abt. Seine Aufgaben umfassten zunächst Reliquienbewachung, herrscherlichen Gottesdienst, seelsorgerlichen Beistand, Beurkundung sowie diplomatische und administrative Tätigkeiten; seit dem Investiturstreit wurden sie zunehmend auf geistliche Aufgaben reduziert, während der Kaplan auf unterer Ebene zum Hilfsgeistlichen in der Pfarrei wurde. Vgl. Fleckenstein, „Kapellan“, in: LexMA 5, Sp. 930."@de ;
    skos:editorialNote "Achtung: Die Abkürzung cap. kann sowohl für capellanus, als auch für capitulum (Kapitel) stehen. Vgl. Päpstlicher Kaplan."@de .

:Klosteramt a owl:Class ;
    rdfs:label "Klosteramt"@de ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Klosteramt ist ein kirchliches Amt, das innerhalb eines Klosters ausgeübt wird und mit einer bestimmten Funktion in der geistlichen, administrativen oder wirtschaftlichen Ordnung der Klostergemeinschaft verbunden ist."@de .

:Koenigin a owl:Class ;
    rdfs:label "Königin"@de ;
    :stringInRGX "regina"@la ;
    rdfs:subClassOf :Herrschaftstraeger ;
    skos:definition "Eine Königin ist eine Frau, die entweder selbst ein Königreich regiert oder als Ehefrau eines Königs den Titel einer Königin trägt."@de .

:Kommissionsvermerk a owl:Class ;
    rdfs:label "Kommissionsvermerk"@de ;
    :stringInRG "commiss."@la,
        "committ."@la ;
    skos:definition "Ein Kommissionsvermerk ist ein Vermerk über die Übertragung der weiteren Bearbeitung, Untersuchung oder Entscheidung eines Falles an eine andere Person oder Institution durch eine kirchliche Autorität,  z. B. durch den Bischof, Erzbischof oder den Papst. Vgl. Bearbeitungshinweise, S. 65."@de ;
    skos:editorialNote "Nicht zu verwechseln mit dem Gnadenerweis „Bitte um Kommission“ (de committ. / de commiss.)."@de ;
    skos:example "RG V 00061: Agnes de Bronchorst (Brouchorst) de illustri gen., can. sec. eccl. [s. Viti] Altinen. (de Elten) Traiect. dioc., in 22 an. sue et. constit., in abbam. d. eccl. el. de disp. sup. def. et. ( committ. mag. Petro de Mera prep. eccl. Embricen. [Traiect. dioc.]) 17. apr. 1443 S 391 146v."@la .

:Name a owl:Class ;
    rdfs:label "Name"@de ;
    :stringInRGX "Henricus Leubing"@la ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Ein Name ist eine sprachliche Bezeichnung für eine Person, einen Ort, eine Institution oder eine andere identifizierbare Entität."@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E41_Appellation> .

:Pfruendenentzug a owl:Class ;
    rdfs:label "Pfründenentzug"@de ;
    :stringInRG "priv."@la ;
    :stringInRGX "privatus"@la ;
    rdfs:subClassOf :Ereignis ;
    skos:altLabel "privatio"@la ;
    skos:definition "in Pfründenentzug ist ein Ereignis, bei dem einer Person eine Pfründe entzogen wird."@de ;
    skos:example "RG I 00029: Albertus ep. Tarbat. S 50 105 (petit div. indulta eligendi confessorem, providendi 2 personis de can. sub expect. preb. etc. privandi adher. Barth. beneficiis eaque aliis conferendi) 50 108 170v 61 6v."@la,
        "RG V 00014: Adam de Mailverch cler. Leod. dioc., ex utr. de mil. gen., cui post priv. Johannis Pollart ob adhes. concil. Basil. post transl. p. dec. eccl. b. Marie Aquen. capel. s. Salvatoris prope et e.m. Aquen. d. dioc. (6 m. arg. ) coll. est de nova prov. 18. sept. 1440 S 367 195vs."@la .

:Praebende a owl:Class ;
    rdfs:label "Präbende"@de ;
    :stringInRG "preb."@la ;
    :stringInRGX "prebenda"@la ;
    rdfs:subClassOf :Einkuenfte ;
    skos:definition "\"Präbende ist ein zuerst in den QQ des 8. Jh. nachweisbaerer Terminus, der damals die tägl. Zuteilung der z. Lebensunterhalt notwendigen Mittel durch den B[ischof] am einen Kanoniker (praebenda sc. pars) bezeichnete. Nach der Aufteilung der Güter der Stifte zw. B[ischöfen] u. Kanonikern bedeutete P[räbende] den auf den einzelnen Kanoniker entfallenden Anteil an Vermögen u. Einkommen. Im Dekretalenrecht wurde die P. als eine Art v. Benefizium begriffen […]. Die P[räbende] unterschied sich indes v. Benefizium durch die period. Neuverteilung der Kurien mit Zubehör u. die Einbehaltung eines Teils des Ertrags z. tägl. Zuteilung als Präsenzgelder. […]\" (Georg May, \"Präbende\", in: LThK 8, Sp. 464f.)."@de .

:Quellenbeleg a owl:Class ;
    rdfs:label "Quellenbeleg"@de ;
    :stringInRGX "27. oct. 1445 S 408 31r"@la ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Quellenbelege sind Nachweise für die den RG-Strukturelementen dargelegten Informationen. Sie beinhalten die Angabe der Fundstelle und ein dazugehöriges Datum, ggf. auch den Zusatz exped. (= ausgestellt am)."@de .

:Rechts-_und_Beurkundungsaemter a owl:Class ;
    rdfs:label "Rechts- und Beurkundungsämter"@de ;
    rdfs:subClassOf :Weltliches_Amt ;
    skos:definition "Rechts- und Beurkundungsämter sind weltliche Ämter, die Aufgaben der Rechtsprechung, Rechtsdurchsetzung, Beglaubigung oder urkundlichen Dokumentation wahrnehmen."@de .

:Stiftsamt a owl:Class ;
    rdfs:label "Stiftsamt"@de ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Stiftsamt ist ein kirchliches Amt, das innerhalb eines Stifts bekleidet werden konnte."@de .

:Vorname a owl:Class ;
    rdfs:label "Vorname"@de ;
    rdfs:subClassOf :Name ;
    skos:definition "Ein Vorname ist der einem einzelnen Menschen zugeordnete persönliche Name, der ihn innerhalb einer Familie oder Personengruppe näher identifiziert."@de .

:Zahlung_fuer_den_Erhalt_einer_Pfruende a owl:Class ;
    rdfs:label "Zahlung für den Erhalt einer Pfründe"@de ;
    rdfs:subClassOf :Person_zahlt_Geld_an_Kammer ;
    skos:definition "Zahlung für den Erhalt einer Pfründe bezeichnet den Zahlungsanlass, bei dem im Zusammenhang mit der Verleihung oder Sicherung einer Pfründe eine Zahlung erfolgt."@de .

:hat_Dauer a owl:DatatypeProperty ;
    rdfs:label "hat Dauer"@de,
        "has duration"@en ;
    rdfs:range xsd:duration ;
    rdfs:subPropertyOf owl:topDataProperty ;
    skos:definition "Diese Data Property ordnet einer Instanz von Activity eine quantifizierte Dauerangabe zu und dient der Angabe der zeitlichen Länge der Aktivität"@de ;
    skos:example "7 an.: RG 3/12: cum disp. retin. dign. cum decan. ad 7 an."@la .

:hat_Prozessbeteiligten a owl:ObjectProperty ;
    rdfs:label "hat Prozessbeteiligten"@de,
        "had litigant"@en ;
    ns1:inverseOf "nimmt teil an als Prozessbeteiligter"@de ;
    rdfs:domain :Gerichtsprozess ;
    rdfs:range :Person ;
    rdfs:subPropertyOf :hat_Beteiligten ;
    skos:definition "Diese Property verbindet eine Instanz der Activity Gerichtsprozess mit einer Person, die an einem Gerichtsprozess beteiligt ist."@de .

:Entsendung a owl:Class ;
    rdfs:label "Entsendung"@de ;
    :stringInRG "destin."@la ;
    :stringInRGX "destinatus"@la,
        "missus"@la ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Eine Entsendung ist ein Ereignis, bei dem eine Person von einem Akteur an einen Ort geschickt wird, um dort eine bestimmte Aufgabe auszuführen."@de ;
    skos:example "Cillinus ep. Pergamen. missus ad partes Germanie ad ep. Forlivien.: recip. 26 fl. 3 baiocos 26.aug.75 FC I 846 199r"@la,
        "RG I 00122: Angelus o. Min. minister generalis a Carolo rege Francorum ad Alamannie partes destinatus A 232 34v 253 511."@la,
        "RG II 00014: Baldo de Lavello utr. iur. doct. causarum palat. ap. advocatus can. Cuman. nuntius ad Lombardiam et Alamanniam destin. m. capiendi etc. Roberto adherentes 15 iul. 1382 V 310 258v."@la .

:Geschlecht a owl:Class ;
    rdfs:label "Geschlecht"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Geschlecht bezeichnet im Kontext des Repertorium Germanicum eine personenbezogene Zuschreibung, die - sofern nicht ausdrücklich genannt - aus dem Vornamen und aus grammatischen Merkmalen der Quelle (z. B. Pronomen) erschlossen wird."@de .

:Gulden a owl:Class ;
    rdfs:label "Gulden"@de,
        "florenus"@la ;
    :stringInRG "fl."@la ;
    rdfs:subClassOf :Waehrung ;
    skos:definition "Ein Gulden ist eine im RG vorkommende Währungseinheit, die auf die 1252 in Florenz geschaffene Goldmünze florenus zurückgeht, deren lateinischer Name vom Florentiner Stadtsymbol, der Lilie (flos), abgeleitet ist. Er wurde in zahlreichen Münzstätten nachgeprägt, kursierte in West-, Mittel- und Nordeuropa und entwickelte sich insbesondere als rheinischer Gulden seit dem späten 14. Jahrhundert zu einer wichtigen Währungsmünze im Reich. Vgl. P. Berghaus, „Gulden“, in: LexMA 4, Sp. 1790–1791."@de .

:Hoehere_Weihegrade a owl:Class ;
    rdfs:label "Höhere Weihegrade"@de,
        "ordines maiores"@la ;
    rdfs:subClassOf :Weihegrad ;
    skos:definition "Die höheren Weihen umfassen das Subdiakonat, Diakonat und Presbyterat."@de .

:Kanoniker a owl:Class ;
    rdfs:label "Kanoniker"@de ;
    :stringInRG "can."@la,
        "canon."@la ;
    :stringInRGX "canonicus"@la ;
    rdfs:subClassOf :Stiftsamt_Amt ;
    skos:definition "Ein Kanoniker ist ein Kleriker, der Mitglied eines Dom- oder Stiftskapitels ist und in der Regel ein Kanonikat mit zugehöriger Kanonikatspfründe besitzt. Das Kanonikat berechtigt zur Teilhabe am Kapitel und seinen Aufgaben, insbesondere am gemeinsamen Gottesdienst und Chorgebet sowie an kapitelbezogenen Entscheidungen; im Verlauf des Mittelalters wurde das Benefizium zum zentralen Bestandteil des Kanonikats, während liturgische Verpflichtungen teilweise an Vikare übergingen. Vgl. R. Schieffer, „Kanoniker“, in: LexMA 5, Sp. 903–904."@de ;
    skos:editorialNote "Im RG sind die Kanoniker eines Stifts mitgemeint, wenn von aep. etc. oder prep. etc. die Rede ist."@de ;
    skos:example "RG IV 14113: Tilmannus Johel (de Lyns) et Symon de Bopardia canonicus eccl. s. Florini in Confluentia Trever. dioc.: de fruct. in absentia 3 oct. 1430 S 262 230v."@la .

:Kardinal a owl:Class ;
    rdfs:label "Kardinal"@de ;
    :stringInRG "card."@la ;
    :stringInRGX "cardinalis"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Kardinal (cardinalis) ist ein hoher, vom Papst ernannter Kleriker des römischen Kardinalskollegiums, das sich aus Kardinalbischöfen, Kardinalpriestern und Kardinaldiakonen zusammensetzt. Der Kardinalat entwickelte sich aus ursprünglich lokalen Funktionen des stadtrömischen Klerus und wurde seit dem 11. Jahrhundert zu einer gesamtkirchlichen Institution mit Mitwirkung an der Leitung der Kirche, besonders im Konsistorium, sowie mit dem seit 1179 ausschließlich den Kardinälen vorbehaltenen Recht der Papstwahl. Vgl. Fürst, „Kardinal“, in: LexMA 5, Sp. 950–952."@de ;
    skos:editorialNote "Das Label Kardinal wird nur vergeben, wenn keine spezifischere Aussage wie Kardinalbischof (ep. card.), Kardinalpriester (presb. card.) oder Kardinaldiakon (diac. card.) getroffen werden kann."@de .

:Kirchlicher_Stand a owl:Class ;
    rdfs:label "Kirchlicher Stand"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Der kirchliche Stand bezeichnet die grundlegende Einteilung der Gläubigen innerhalb der Kirche nach ihrer Rolle und Lebensform, wobei zwischen Laien und Klerikern unterschieden wird."@de ;
    skos:editorialNote "Kann nicht als Typ über P2 modelliert werden, wenn wir Übergange einer Person vom Laien- in den Klerikerstand modellieren wollen."@de .

:Kloster a owl:Class ;
    rdfs:label "Kloster"@de ;
    :stringInRG "mon."@la ;
    :stringInRGX "monasterium"@la ;
    rdfs:subClassOf :Religioese_Gemeinschaft ;
    skos:definition "Ein Kloster ist eine religiöse Gemeinschaft, in der Mönche oder Nonnen nach festen Regeln zusammenleben."@de .

:Klosteramt_Amt a owl:Class ;
    rdfs:label "Klosteramt Amt"@de ;
    rdfs:subClassOf :Klosteramt ;
    skos:definition "Der Sammelbegriff Klosteramt Amt umfasst Klosterämter ohne Leitungsfunktion"@de .

:Kommunale_Aemter a owl:Class ;
    rdfs:label "Kommunale Ämter"@de ;
    rdfs:subClassOf :Weltliches_Amt ;
    skos:definition "Kommunale Ämter sind weltliche Ämter, die innerhalb einer Stadt oder Gemeinde Leitungs-, Verwaltungs-, Beratungs- oder Gerichtsaufgaben wahrnehmen."@de .

:Kurie a owl:Class ;
    rdfs:label "Kurie"@de ;
    rdfs:subClassOf :Institution ;
    skos:definition "Eine Kurie ist eine Institution, die als zentraler Verwaltungsapparat eines Herrschers oder geistlichen Oberhaupts fungiert und Aufgaben der Regierung, Verwaltung und Rechtsprechung unterstützt."@de .

:Kurienprokurator a owl:Class ;
    rdfs:label "Kurienprokurator"@de ;
    :stringInRG "proc."@la ;
    :stringInRGX "procurator"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:definition "Ein Kurienprokurator ist ein an der päpstlichen Kurie tätiger bevollmächtigter Vertreter, der für seine Auftraggeber vor Gericht (ad agendum) oder in der Kanzlei (ad impetrandum) handelte. Seine Aufgaben umfassten insbesondere die Erlangung päpstlicher Urkunden, den Einspruch gegen Urkunden konkurrierender Petenten und die Übernahme der Annatenverpflichtung, für die er persönlich haftete. Die Prokuratoren unterstanden der Aufsicht des Auditor litterarum contradictarum; seit dem 14. Jahrhundert waren sie auch an der Ausstellung bestimmter Urkunden beteiligt, und ihre Funktion verengte sich teilweise zu einem förmlichen Kurienamt. Vgl. Th. Frenz, „Procurator“, in: LexMA 7, Sp. 238."@de ;
    skos:editorialNote "Die Abkürzung proc. ist im RG kontextabhängig zu prüfen, da sie manchmal für Prokurator, häufig aber für Gerichtsprozess (processus) steht."@de ;
    skos:example "RG II 00021: Bertoldus abb. mon. s. Egidii Brunswic. o. s. Ben. sol. p. m. Sifridi de Verden proc. 6 apr. 1387 047 40 et 40v."@la,
        "RG VI 00211: Andreas Ruperti (Roberti) o. b. Marie Theotonicorum procurator gen. ac castellanus castri s. Angeli de Urbe supplic. Gerardo de Herwen cler. Traiect. dioc. litt. ap. abbrev. (cetera desunt) S 418 291r."@la .

:Niedere_Weihegrade a owl:Class ;
    rdfs:label "Niedere Weihegrade"@de,
        "ordines minores"@la ;
    rdfs:subClassOf :Weihegrad ;
    skos:definition "Die niederen Weihen umfassen den Ostarier, Exorzist, Lektor und Akolyth."@de ;
    skos:editorialNote "Im RG kommen nur die Weihegrade Akolyth und seltener Lektor vor."@de .

:Personengruppe a owl:Class ;
    rdfs:label "Personengruppe"@de ;
    :stringInRGX "6000 parochiani"@la,
        "etc."@la ;
    rdfs:subClassOf :Akteur ;
    skos:definition "Eine Personengruppe ist ein Akteur, der aus mehreren Personen besteht und im Text als zusammengehörige Gruppe genannt wird."@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E74_Group> ;
    skos:example "\"6000 parochiani\": RG IX 01002: Daventria (Davantria) Proconsules et consules et commune op. D. Traiect. dioc. referentes quod d. op. adeo populosum exist. quod infra limites eccl. b. Marie ( p. secularem regi solite) quidem 8000 et infra lim. eccl. s. Nicolai ep. ( p. religiosum o. Prem. regi solite) 6000 parochiani existunt et quod ob nonnullas nundinas mercatores de diversis partibus confluunt: de indulto ut dd. eccl. p. presb. idoneos in theol. aut in altero iurium doct. vel saltem in eisdem theol. seu altero iurium lic. gubernari valeant 22. oct. 1467 S 616 16vs."@la,
        "\"etc.\": RG IV 00361: […] de gr. ad coll. ep. etc. Brixin. […]"@la .

:Pfruendenstatus_Einkommen a owl:Class ;
    rdfs:label "Pfründenstatus Einkommen"@de ;
    rdfs:subClassOf :Pfruendenstatus ;
    skos:definition "Der Pfründenstatus Einkommen ist eine Angabe dazu, ob eine Pfründe mit einer Präbende, also einem Einkommen, verbunden ist. Dies betrifft in der Regel Stiftsämter, seltener auch Pfarrämter."@de ;
    skos:editorialNote "Die Klasse umfasst die Individuals „mit Präbende“, „ohne Präbende“ und „mit Anwartschaft auf Präbende“."@de .

:Recht a owl:Class ;
    rdfs:label "Recht"@de ;
    rdfs:subClassOf :Studienfach ;
    skos:definition "Recht bezeichnet als Studienfach den gelehrten Bereich, der sich mit der systematischen Lehre und Auslegung von Rechtsnormen befasst."@de .

:Regulaerer_Prozessausgang a owl:Class ;
    rdfs:label "Regulärer Prozessausgang"@de ;
    rdfs:subClassOf :Prozessausgang ;
    skos:definition "Der Prozess endet mit einem Urteil."@de .

:Religioese_Laienvereinigung a owl:Class ;
    rdfs:label "Religiöse Laienvereinigung"@de ;
    rdfs:subClassOf :Religioese_Gemeinschaft ;
    skos:definition "Eine religiöse Laienvereinigung ist ein Zusammenschluss von Laien, die ohne Ordensgelübde gemeinschaftlich ein religiös geprägtes Leben führen."@de .

:Servitienzahlung a owl:Class ;
    rdfs:label "Servitienzahlung"@de ;
    :stringInRG "serv."@la ;
    rdfs:subClassOf :Zahlung_fuer_den_Erhalt_einer_Pfruende ;
    skos:definition "Eine Servitienzahlung ist eine an Papst und Kardinäle zu leistende Abgabe für ein im Konsistorium verliehenes Benefizium, insbesondere ein Bistum oder eine Abtei, die seit dem 14. Jahrhundert in Raten zu entrichten war. Vgl. Bäumer, „Servitien“, in: LexMA 7, Sp. 1795."@de .

:Stift a owl:Class ;
    rdfs:label "Stift"@de ;
    rdfs:subClassOf :Religioese_Gemeinschaft ;
    skos:definition "Ein Stift ist eine geistliche Korporation an einer Kirche, deren Mitglieder als Kanoniker oder Kanonissen ohne Mönchsgelübde nach eigenen Ordnungen und aus dem Stiftungsvermögen leben. Zu seinen zentralen Aufgaben gehören das gemeinsame Chorgebet und der liturgische Dienst an der Stiftskirche. Vgl. I. Crusius, „Stift“, in: LexMA 8, Sp. 171–173."@de ;
    skos:editorialNote "Stifte können im RG wie Klöster mit mon. bezeichnet werden. Daneben begegnen je nach Stiftstyp spezifischere Bezeichnungen: eccl. mit Diözese kann auf ein Domstift verweisen, colleg. eccl. auf ein Kollegiatstift. Kanonissenstifte werden im RG vor allem indirekt erkennbar, wenn eine Frau als canonissa bezeichnet und anschließend ihr Stift genannt wird, etwa Elsa de Erpach canonissa eccl. in Freden Monast. dioc. (RG VI 01123)."@de .

:Zahlungsmodalitaet a owl:Class ;
    rdfs:label "Zahlungsmodalität"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Eine Zahlungsmodalität ist die Art und Weise, in der eine Geldzahlung geleistet wird."@de .

:bezieht_sich_auf a owl:ObjectProperty ;
    rdfs:label "bezieht sich auf"@de,
        "refers to"@en ;
    rdfs:domain owl:Thing ;
    rdfs:range owl:Thing ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt eine inhaltliche Bezugnahme zwischen zwei Instanzen beliebiger Klassen her und ermöglicht es, Sachverhalte, Vorgänge oder Entscheidungen miteinander zu verknüpfen, etwa wenn ein Ereignis auf ein anderes Bezug nimmt."@de ;
    skos:editorialNote "Im Unterschied zu P67 refers to (is referred to) in CIDOC CRM, das keine Beziehungen zwischen Ereignissen vorsieht, ist diese Property bewusst domänen- und bereichsoffen angelegt, um solche Verknüpfungen für das vorliegende Material zu ermöglichen."@de .

xsd:duration a rdfs:Datatype ;
    rdfs:label "xsd:duration"@de .

:Ablass a owl:Class ;
    rdfs:label "Ablass"@de ;
    :stringInRG "indulg."@la,
        "relax."@la ;
    :stringInRGX "indulgentia"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:altLabel "Indulgenz"@de ;
    skos:definition "Ein Ablass ist ein Nachlass von Sündenstrafen. Vgl. Bearbeitungshinweise, S. 26, 60. \"Ablassprivilegien werden in der Regel zugunsten von Kirchen verliehen. Zu den Ablasswerken, die der Erwerber erfüllen muss, können nicht nur geistliche Übungen, sondern auch konkrete Hilfe bei der baulichen Sanierung oder beim Neubau der betreffenden Kirche gehören. Sie bleiben in der Regel unberücksichtigt. Die Anzahl der zu erwerbenden Ablasszeit steht im Genitiv (7 annorum, 100 dierum) und wird im Regest angegeben. Weggelassen wird der Zusatz et totidem quadragenarum (vierzigtägiges Fasten). Ebenso wird der Hinweis auf die Festtage, an denen die Ablässe gelten sollen, unterdrückt (in den Suppliken oft generell: in duobus festis). Im Genehmigungsvermerk der Suppliken wird gelegentlich die Ablasszeit geändert, was festgehalten werden sollte (de indulg. 10 an., Conc. 7 an.). Die Ablassprivilegien werden in der Regel auf Dauer (perpetue) gewährt; im Genehmigungsvermerk kann jedoch die Geltungsdauer befrist werden. Dies wird jedoch im Regest in der Regel nicht mitgeteilt, da es sonst leicht zu Verwechslungen mit den Ablasszeiten kommt (conc. 7 an., conc. ad 7 an.). Gelegentlich werden auch vollkommene Ablässe (indulg. plen.) für einzelne Kirchen beantragt. Wird ein Ablassprivileg ad instar verliehen, so sollte die Kirche, nach der der Ablass sich richtet, im Regest genannt werden (z. B. S. Francesco in Assisi, S. Marco in Venedig)."@de ;
    skos:editorialNote """Die Abkürzung relax. i. S. v. Indulgenz findet sich nur in den RG-Bänden 6 und 7.

Der Begriff indulgentia darf nicht mit dem Begriff indultum verwechselt werden, der im allgemeinen Sinn von gratia, licentia oder dispensatio gebraucht wird (Bearbeitungshinweise, S. 60)."""@de ;
    skos:example "RG 6/5255: […] par. eccl. s. Nicolai Halberstad. dioc. : supplic. Friderico marchione Brandenburg. de relax. Fiat de 5 an. 8. mart. 1449 S 434 97r."@la,
        "RG V 00073: RG V 00073 - Aybling Frising. dioc. par. eccl. b. Marie in A.: de indulg. 19. iul. 1435 S 316 87vs."@la,
        "RG VI 00126: Aldenburg eccl. s. Georgii mart. in op. Nuemburg. dioc. : supplic. Frederico duce Saxonie de relax. 7 an. 21. nov. 47 S 421 85vs, Fiat de 3 an. 3. mai. 1448 V 387 331rs."@la,
        "translatio indulgentiae: RG VI 05089: […] de transl. indulg. in die s. Theoderi mart. p. Eugenium IV. conc. ad festum pasce […]"@la .

:Beauftragung a owl:Class ;
    rdfs:label "Beauftragung"@de ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Die Klasse Beauftragung bezeichnet den formellen Akt, durch den einer Person oder Institution die Wahrnehmung einer bestimmten Aufgabe Funktion oder Handlung ausdrücklich übertragen wird."@de .

:Familienstand a owl:Class ;
    rdfs:label "Familienstand"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Der Familienstand ist eine Angabe zum Ehestatus einer Person."@de ;
    skos:editorialNote "Die Angabe kann sich bei mehreren Auftritten derselben Person im RG ändern."@de .

:Geldsumme a owl:Class ;
    rdfs:label "Geldsumme"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Eine Geldsumme ist ein in einer Währung oder Rechnungseinheit angegebener Geldbetrag."@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E97_Monetary_Amount> ;
    skos:example "N. N. N. N. solv. 30 fl. pro ann. can. et preb. eccl. s. Servatii Traiect. Leod. dioc. 7. apr. 1445 Paris, Q. A. 1 microf. p. 311."@la .

:Graf a owl:Class ;
    rdfs:label "Graf"@de ;
    :stringInRG "com."@la ;
    :stringInRGX "comes"@la ;
    rdfs:subClassOf :Herrschaftstraeger,
        :Sozialer_Stand ;
    skos:definition "Ein Graf ist ein hochrangiger weltlicher Amtsträger oder Herrschaftsträger, dessen Titel je nach Zeit, Raum und Zusammensetzung eine stärker amtsrechtliche oder stärker herrschaftliche Stellung bezeichnet. Vgl. M. Borgolte, „Graf (Karolingerzeit und Deutsches Reich)“, in: LexMA 4, Sp. 1633–1635; M. Borgolte, „Grafschaft, Grafschaftsverfassung“, in: LexMA 4, Sp. 1635–1636; Werner Hechberger, „Graf, Grafschaft“, in: Handwörterbuch zur deutschen Rechtsgeschichte, Band 2, Lieferung 11, 2012, Sp. 509–522."@de ;
    skos:editorialNote "Wenn kein Herrschaftsgebiet zum Titel genannt wird, wird „Graf“ als Angabe zum sozialen Stand gefasst; wenn ein Herrschaftsgebiet genannt wird, als Weltliches Amt."@de ;
    skos:example "RG 2/15: Bamberga ep.: m. publ. in Bamberg. Herbip. Constant. Argent. Spiren. Wormat. Verden. civ. et dioc. indulg. que concedi consuevit proficiscentibus in terre s. subsidium pro omnibus qui ad expugnationem Roberti antipape, Ludovici ducis Andegaven., Amedei com. Sabaudie, Petri com. Gebenn., Fulcheti de Saltu senescalli Provincie ministrabunt 13 febr. 1382 V 310 309v."@la,
        "RG 4/40: Adolphus dux Cliven. et comes de Marka de gr. Colon. pro Johanne de Hessen cler. d. dioc.; pro Theoderico Stock mag. in art., n. o. can. et preb. eccl. s. Clementis in Wisschel ac par. eccl. in Brinen d. dioc.; pro Wilhelmo Raiscopp fam. et secr. cler., n. o. benef. Tornac. dioc.; pro Euerhardo Piil cler. fam. et secr., n. o. vicar. ad alt. s. Katherine in par. eccl. in Ham d. dioc.; pro Alberto Pape cler.; pro Arnoldo Heymeriik cler. 12 mai. 1421 S 157 382v."@la .

:Kuriennotar a owl:Class ;
    rdfs:label "Kuriennotar"@de,
        "notarius apostolicus"@la ;
    :stringInRGX "notarius curie"@la ;
    rdfs:subClassOf :Kuriales_Amt ;
    skos:altLabel "officium tabellionatus"@la,
        "s. palatii notarius"@la ;
    skos:definition "Ein Notar ist ein kurialer Amtsträger, der an der päpstlichen Urkundenausstellung mitwirkte, indem er Bittgesuche der Petenten entgegennahm, die Entscheidung des Papstes einholte sowie Konzept und Reinschrift anfertigte. Die päpstliche Kurie griff zunächst auf stadtrömische Notare, besonders die sieben Regionarnotare, zurück; seit dem Reformpapsttum wurden diese durch vom Papst abhängige Pfalznotare verdrängt, die vom 12. Jahrhundert an allein tätig waren. Die notarii apostolici beziehungsweise notarii nostri wurden bei der Urkundenausstellung von Abbreviatoren und Skriptoren unterstützt, im 14. Jahrhundert jedoch weitgehend aus der praktischen Mitwirkung verdrängt: Die Kanzleireform Johannes’ XXII. entzog ihnen die Gnadensachen und beschränkte sie auf Justizsachen. Im 15. Jahrhundert waren sie praktisch nicht mehr tätig, sondern bezogen vor allem Taxen bei der Ausstellung von Justizbriefen und Konsistorialprovisionen; zur Unterscheidung von anderen kurialen Notaren wurde für die Kanzleinotare die Bezeichnung Protonotar üblich. Vgl. Thomas Frenz, „Notarius“, in: LexMA 6, Sp. 1275–1276."@de ;
    skos:editorialNote "Der Kanzleinotar (notarius cancellarie) wird bei Frenz als Spezialnotar des Kanzleileiters erwähnt, ist im RG aber bislang scheinbar nicht nachweisbar. Vgl. Thomas Frenz, „Notarius“, in: LexMA 6, Sp. 1275–1276."@de .

:Mangel a owl:Class ;
    rdfs:label "Mangel"@de ;
    :stringInRG "def."@la ;
    :stringInRGX "defectus"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Umstand, der einem Weiheempfang oder einer Pfründe im Wege steht. Manche Mängel verschwinden mit der Zeit, andere sind dauerhaft. Mängel können mit einer Dispens beseitigt werden."@la .

:Pfruendenstatus a owl:Class ;
    rdfs:label "Pfründenstatus"@de ;
    skos:definition "Ein Pfründenstatus ist eine Angabe, die den Zustand, die Ausstattung oder die Inhabungsform einer Pfründe näher bestimmt."@de .

:Pfruendenstatus_Besetzung a owl:Class ;
    rdfs:label "Pfründenstatus Besetzung"@de ;
    rdfs:subClassOf :Pfruendenstatus ;
    skos:definition "Der Pfründenstatus Besetzung ist eine Angabe dazu, ob eine Pfründe besetzt, vakant oder vor Gericht umstritten ist."@de ;
    skos:editorialNote "Die Klasse umfasst die Individuals „besetzt“, „gegenwärtig vakant“, „zukünftig vakant“ und „umstritten“."@de .

:Prozessausgang a owl:Class ;
    rdfs:label "Prozessausgang"@de ;
    skos:definition "Das Ergebnis eines Gerichtsprozesses."@de .

:Weihegrad a owl:Class ;
    rdfs:label "Weihegrad"@de,
        "ordo"@la ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Ein Weihegrad ist eine Stufe des kirchlichen ordo, durch die ein Kleriker die innere Befähigung zur Ausübung von Weihegewalt erhält, deren tatsächliche Ausübung jedoch der rechtlichen Übertragung durch den Bischof bedarf. Die Weihegrade wurden in höhere und niedere Weihen unterschieden; zu den höheren zählten insbesondere Priester und Diakone sowie seit dem 12. und beginnenden 13. Jahrhundert auch der Subdiakonat, zu den niederen Ostiarier, Lektoren, Exorzisten und Akolythen. Vgl. Sägmüller, Kirchenrecht I, 1914, S. 275; R. Puza, „Weihe, -grade, -hindernisse“, in: LexMA 8, Sp. 2104–2106."@de .

:Amt a owl:Class ;
    rdfs:label "Amt"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Ein Amt ist eine offizielle Stellung oder Funktion, die eine Person innerhalb einer Organisation, eines Königreiches oder einer Kirche innehat. Es kann mit Einnahmen verbunden sein oder ehrenhalber ausgeübt werden."@de .

:Bestaende_aus_Paris a owl:Class ;
    rdfs:label "Bestände aus Paris"@de ;
    rdfs:subClassOf :Kuriale_Ueberlieferungseinheit ;
    skos:definition "Bestände aus Paris ist ein Übergriff für kuriale Überlieferungseinheiten, die aktuell in Paris aufbewahrt werden."@de .

:Bischof a owl:Class ;
    rdfs:label "Bischof"@de ;
    :stringInRG "ep."@la,
        "episc."@la,
        "epp."@la ;
    :stringInRGX "antistes"@la,
        "episcopalis"@la,
        "episcopatus"@la,
        "episcopus"@la ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Bischof ist ein Kleriker, der einer Diözese vorsteht und in ihr geistliche, administrative und richterliche Leitungsaufgaben wahrnimmt. Vgl. Pennington/Biedermann/Hergemöller/Ott/Richter/Manselli, „Bischof, -samt“, in: LexMA 2, Sp. 228–235."@de ;
    skos:example "RG VI 00137: Altdorff mon. o. s. Ben. Argent. dioc. : supplic. Ruperto ep. Argent. de relax. 7 an., quia devastatum fuit p. armig. scortatores nunc. 5. apr. 1453 S 465 75vs, L 483 209rs."@la .

:Fundstelle a owl:Class ;
    rdfs:label "Fundstelle"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:altLabel "Quelle"@de ;
    skos:definition "Eine Fundstelle ist eine umfassende Quellenangabe, die aus der kurialen Überlieferungseinheit, der Bandangabe und der Folio- bzw. Microfilmangabe besteht. Gemeinsam mit dem Fundstellendatum bildet die Fundstelle den Quellenbeleg."@de .

:Kapelle a owl:Class ;
    rdfs:label "Kapelle"@de ;
    :stringInRGX "capella"@la ;
    rdfs:subClassOf :Kirchliche_Institution ;
    skos:definition "Eine Kapelle ist ein kleinerer Sakralraum, der meist von einer Kirche abhängig ist und für bestimmte liturgische Handlungen, private Andachten oder besondere Personengruppen bestimmt sein kann. Sie kann Teil einer größeren Kirche, eines Klosters, eines Hospitals oder eines weltlichen Gebäudes (z.B. Schloss) sein oder als eigenständiger Bau bestehen."@de .

:Markgraf a owl:Class ;
    rdfs:label "Markgraf"@de ;
    :stringInRG "march."@la ;
    :stringInRGX "marchio"@la ;
    rdfs:subClassOf :Graf ;
    skos:definition "Ein Markgraf ist ein Graf, der mit der Herrschaft über eine Mark als Grenzgebiet betraut ist und dort militärische Sicherungsaufgaben sowie administrative Aufgaben wahrnimmt, insbesondere zur Einbindung des Gebiets in den Reichsverband. Vgl. LexMA 6, Sp. 299."@de .

:Markgrafschaft a owl:Class ;
    rdfs:label "Markgrafschaft"@de ;
    rdfs:subClassOf :Grafschaft .

:Pfarrkirchenamt a owl:Class ;
    rdfs:label "Pfarrkirchenamt"@de ;
    rdfs:subClassOf :Kirchliches_Amt ;
    skos:definition "Ein Pfarrkirchenamt ist ein Amt, das an einer Pfarrkirche bestehen kann."@la .

:Pfruendenpflicht a owl:Class ;
    rdfs:label "Pfründenpflicht"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Pflichten, die mit einer Pfründe verbunden sind."@de .

:Religioese_Gemeinschaft a owl:Class ;
    rdfs:label "Religiöse Gemeinschaft"@de ;
    rdfs:subClassOf :Kirchliche_Institution ;
    skos:definition "Eine religiöse Gemeinschaft ist eine institutionalisierte Niederlassung von semi-religiösen und religiösen Gemeinschaften, insbesondere einer Ordensgemeinschaft (Kloster) bzw. Kollegien von in Gemeinschaft lebenden Klerikern (Stift)."@de .

:Stiftsamt_Amt a owl:Class ;
    rdfs:label "Stiftsamt Amt"@de ;
    rdfs:subClassOf :Stiftsamt ;
    skos:definition "Ein Stiftsamt Amt ist ein Stiftsamt ohne Leitungsaufgaben innerhalb des Stifts."@de .

:Weltliches_Amt a owl:Class ;
    rdfs:label "Weltliches Amt"@de ;
    rdfs:subClassOf :Amt ;
    skos:definition "Ein weltliches Amt ist eine offizielle Stellung oder Funktion, die eine Person im höfischen Kontext (Fürstenhof, Bischofshof etc.) oder als städtischer Funktionsträger (Bürgermeister, Kanzler einer städtischen Kanzlei, Zunftmeister) einnahm."@de .

:Zahlung_fuer_Besiegelung a owl:Class ;
    rdfs:label "Zahlung für Besiegelung"@de ;
    :stringInRG "pro sigillo"@la ;
    rdfs:subClassOf :Person_zahlt_Geld_an_Kammer ;
    skos:definition "Zahlung für Besiegelung bezeichnet den Zahlungsanlass, bei dem für das Anbringen eines Siegels an einer Urkunde eine Gebühr entrichtet wird."@de ;
    skos:editorialNote "[solv.] pro sigillo […] nur in RG 4-6"@de ;
    skos:example "RG IV 00778: Balduinus (de Wenden) prior mon. s. Michaelis Lunenborg. o. s. Ben. Verden. dioc. presb. decr. doct. solv. pro sigillo 1 fl. mart. 1419 SM 1 86v. solv. pro sigillo 1 fl. 17 apr. 1420 SM 1 95v. solv. pro sigillo 4 fl. 29 nov. 1420 SM 1 98v."@la .

:Zensurstrafe a owl:Class ;
    rdfs:label "Zensurstrafe"@de ;
    :stringInRG "cens."@la,
        "censura"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Zensurstrafe bezeichnet die Klasse kirchlicher Strafmaßnahmen, die als geistliche Sanktionen zur Ahndung von Vergehen und zur Erzwingung von Gehorsam verhängt werden, wobei manche Zensuren ipso facto eintreten und andere erst durch ein Urteil ausgesprochen werden."@de ;
    skos:example "RG IV 00574: Argentina mag. civium etc.: de absol. a censuris quas incurrerunt in controversia inter eos et Wilhelmum ep. Argent. 5 aug. 1430 S 261 37v."@la,
        "RG VIII 01644: […] de abol. censuras […]"@la .

:hat_Familienbeziehung_zu a owl:ObjectProperty ;
    rdfs:label "hat Familienbeziehung zu"@de,
        "has family relationship with"@en ;
    rdfs:domain :Person ;
    rdfs:range :Person ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property stellt die Beziehung zwischen zwei Instanzen der Klasse Person her und gibt an, dass zwischen ihnen eine familiäre Beziehung besteht."@de .

:Akademischer_Grad a owl:Class ;
    rdfs:label "Akademischer Grad"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Akademische Grade sind an Universitäten erworbene Abschlüsse, die anschließend offiziell als Titel angeführt werden dürfen."@de ;
    skos:editorialNote "Im RG werden akademische Grade meist mit dem Studienfach bzw. den Studienfächern genannt, in denen sie erlangt wurden. Das Fach bzw. die Fächer können im RG-Text vor oder nach dem akademischen Grad stehen."@de,
        "Manche Personen haben mehrere akademische Grade."@de .

:Beruf a owl:Class ;
    rdfs:label "Beruf"@de ;
    skos:altLabel "occupation"@en ;
    skos:definition "Ein Beruf ist eine dauerhafte, qualifizierte Tätigkeit, die eine Person zur Sicherung ihres Lebensunterhalts ausübt."@de .

:Expeditionsmodalitaet a owl:Class ;
    rdfs:label "Expeditionsmodalität"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Eine Expeditionsmodalität ist eine Angabe zur Art oder Weise der Expedition eines päpstlichen Gnadenbriefes."@de ;
    skos:editorialNote "Expeditionsmodalitäten können in Regesten sowohl zu bereits ausgestellten Briefen als auch zu Fällen begegnen, in denen der Ausstellungsstatus des Briefes nicht bekannt ist. Beispiele sind RG IV 00509 (motu proprio für eine Provision, Lateranregister) und RG IV 00241 (motu proprio, Supplikenregister)."@de .

:Gerichtsprozess a owl:Class ;
    rdfs:label "Gerichtsprozess"@de ;
    :stringInRG "litig."@la,
        "proc."@la ;
    :stringInRGX "causa"@la,
        "lis"@la,
        "processus"@la ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Ein Gerichtsprozess ist ein rechtlich geregeltes Verfahren vor einem zuständigen Gericht, in dem ein Rechtsstreit zwischen zwei oder mehr Parteien geprüft und durch ein Urteil oder einen Beschluss entschieden wird."@de ;
    skos:editorialNote """Achtung: Die Bezeichnung proc. kann je nach Kontext neben Gerichtsprozess auch für Prokurator oder procedere stehen.

Da kein Verursacher im Sinne von P14 und P14.1 vorliegt, werden alle Beteilgten über P11 an das Event modelliert.

Wer den Prozess gegen wen zuerst eröffnet hat, geht aus den RG-Einträgen nicht sicher hervor. Deshalb sehen wir von einer Unterscheidung zwischen Kläger und Beklagter ab und sprechen freier von Prozessbeteiligten, zu denen darüber hinaus auch noch weitere Personen wie der Rechtsbeistand oder Prozessvorsteher zählen."""@de ;
    skos:example "RG II 06298: […] cass. processus ab Urbano VI contra eum fact. […]"@la,
        "RG III 00015: Bertoldus Denen (Deynen) de Wildunghen lic. in decr., in iure can. lic. prov. super can. et preb. maiore ac prepos. eccl. Lubic. vac. per ob. Nicolai de Insula, collect. in dioc. Lubic., n. o. proc. de can. et preb. eccl. Herbip. ( dim. ) ac archidiac. in Ippenhouen in eccl. Herbip. ( dim. ) 7 iul. 1409 L 138 187 (cassata!)."@la,
        "RG IV 10880: […] m. aggravandi processus contra nob. Sibrandum Lubrandi domicellum d. dioc. qui (ut quond. Edo Wemkens laicus) ipsum M. spoliari fecit […]"@la,
        "RG V 00081: Albanus Seyfricstorffer de surrog. ad iur. Jacobi Smid ( resig. ) in par. eccl. in Otting Salzeburg. dioc. (12 m. arg., quam ipse A. possidet) sup. qua vac. p.o. Johannis Smalczl litig. contra Martinum Lienprechil 26. oct. 1437 S 341 174vs."@la,
        "RG VI 02822: […] de commiss. ad abol. litis inter eum et exemptos in civit. et dioc. Eistet. […]"@la,
        "RG VIII 00135: […] de advoc. et commiss. cause […]"@la .

:Kirche a owl:Class ;
    rdfs:label "Kirche"@de ;
    :stringInRG "eccl."@la ;
    :stringInRGX "ecclesia"@la ;
    rdfs:subClassOf :Kirchliche_Institution ;
    skos:definition "Eine Kirche ist eine kirchliche Organisationseinheit, die mit einem Sakralgebäude verbunden ist, über eigenes Personal und Pfründen verfügen kann und Rechte sowie Pflichten in der Seelsorge der Gläubigen besitzt."@de ;
    skos:editorialNote "Bezeichnungen wie \"d. eccl.\" bedeuten, dass im Text vorher bereits eine Institution genannt wurde, auf die hier in Kurzform referenziert wird."@de .

:Kuriale_Institution a owl:Class ;
    rdfs:label "Kuriale Institution"@de ;
    rdfs:subClassOf :Kirchliche_Institution ;
    skos:definition "Eine kuriale Institution ist eine Institution der päpstlichen Kurie, die dauerhaft mit bestimmten Verwaltungs-, Rechts- oder Gnadenkompetenzen im Dienst des Papstes betraut ist."@de .

:Nachbesserung a owl:Class ;
    rdfs:label "Nachbesserung"@de ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition "Nachbesserung bezeichnet einen päpstlichen Gnadenakt, durch den ein bereits gewährter oder beantragter Rechtszustand nachträglich ergänzt, berichtigt oder wirksam gemacht wird."@de .

:Personenzuschreibung a owl:Class ;
    rdfs:label "Personenzuschreibung"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Eine Personenzuschreibung ist eine Angabe zur näheren Bestimmung einer Person, die weder einen sozialen Stand noch ein Amt bezeichnet."@de .

:Pfruendenvergabe a owl:Class ;
    rdfs:label "Pfründenvergabe"@de,
        "provisio"@la ;
    rdfs:subClassOf :Gnadenerweis ;
    skos:definition """Eine Pfründenvergabe ist die rechtmäßige Besetzung einer vakanten Pfründe / eines mit einer Pfründe verbundenen Kirchenamtes durch die zuständige kirchliche Autorität zugunsten einer geeigneten Person. Sie kann in den Quellen u. a. als provisio, collatio, institutio, donatio, concessio oder assignatio bezeichnet werden. 
Die Provision umfasst nach Sägmüller die Bezeichnung der Person (designatio personae), die Übertragung des Benefiziums oder Titels (collatio beneficii sive tituli) und die Einweisung in den Besitz der Pfründe (institutio corporalis oder realis oder actualis, investitura); bei Bischöfen entspricht dem die inthronisatio, bei Kanonikern die installatio.
Von der rechtmäßigen Pfründenvergabe abzugrenzen sind unrechtmäßige Formen der Amts- oder Pfründenerlangung: Der unbefugte Besetzende begeht usurpatio, bei Gewaltanwendung invasio; die unrechtmäßig eingesetzte Person ist ein intrusus. Vgl. Sägmüller, Kirchenrecht I, 1914, S. 312–315."""@de ;
    skos:example "\"Fakultät für Bischöfe zur alternierenden Besetzung von Pfründen\" (Bearbeitungshinweise, S. 67): RG IX 02408: […] de alternativa videlicet fac. disponendi sup. benef. vacat. […]"@la,
        "RG I 00219: […] diverse fac.: […] recipiendi resignationem benef. et conferendi aliis […]"@la,
        "RG VI 02822: […] de fac. coll. 2 benef. eccles., ut liberare possit laic. in servitiis suis detentum 6. iun. 1448 S 428 114rs."@la .

:Stiftsamt_Leitung a owl:Class ;
    rdfs:label "Stiftsamt Leitung"@de ;
    rdfs:subClassOf :Stiftsamt ;
    skos:altLabel "Dignität"@de ;
    skos:definition "Ein Stiftsamt Leitungsamt ist ein Stiftsamt, das mit Leitungsaufgaben oder herausgehobenen Vorrechten innerhalb des Stifts verbunden ist. Zu den leitenden Stiftsämtern gehören insbesondere Propst und Dekan; je nach Stift konnten auch weitere Ämter wie Scholaster, Kantor, Kustos oder Kellner zu den Prälaturen oder herausgehobenen Ämtern gerechnet werden. Vgl. Wentz/Schwineköper 1,1, S. 133."@de .

:Studienfach a owl:Class ;
    rdfs:label "Studienfach"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Ein Studienfach ist ein klar abgegrenztes akademisches Wissens- und Lehrgebiet, das an einer Universität im Rahmen eines Studiums systematisch vermittelt wird."@de .

:Bestaende_aus_Florenz a owl:Class ;
    rdfs:label "Bestände aus Florenz"@de ;
    rdfs:subClassOf :Kuriale_Ueberlieferungseinheit ;
    skos:definition "Bestände aus Florenz ist ein Übergriff für kuriale Überlieferungseinheiten, die aktuell in Florenz aufbewahrt werden."@de .

:Geldzahlung a owl:Class ;
    rdfs:label "Geldzahlung"@de ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Eine Geldzahlung ist die Übergabe von Geld von einer Partei an eine andere zur Erfüllung einer Verpflichtung, sei es aufgrund eines Vertrages, einer gesetzlichen Forderung oder einer freiwilligen Leistung."@de ;
    skos:editorialNote "Achtung: Die Bezeichnung sol. kann abhängig vom Kontext für eine Währung (solidus = Schilling) oder für solutus bzw. soluta (gelöst, gezahlt, ledig) stehen."@de,
        "Für alle Unterarten von Geldzahlungen gilt hinsichtlich der Zahlungsbeauftragten: Sie sind optional; der Zahlungsbeauftragte wird durch die Abkürzungen p. (per) oder p. m. (per manus) vor einem Personennamen gekennzeichnet."@de,
        "Geldzahlungen enthalten Angaben zur Höhe der Zahlung (in Form einer Zahl) und die Währung."@de,
        """Geldzahlungen können Gegenstand eines Zahlungsaufschubes (prorogatio; concessio moratorii) sein: 
- RG I 01014: […] prorog. serv. […].
- RG IX 06248: […] m. conc. moratorii 3 an. de satisfaciendo creditoribus […]"""@de,
        """Zum nicht-zahlen-müssen von Geldzahlungen:
- declaratio:  RG V 00377: […] et de decl., quod ad plus n. teneantur […]
- concessio: RG IV 10083: […] de conc. quod n. solvere teneantur decimas et primitias rectoribus par. eccl. […]
- declaratio: RG V 01807: […] de decl. quod ipse Ph. de S. ad solut. d. pens. n. teneatur […]"""@de .

:Herrschaftsnahe_Verwaltungs-_und_Hofaemter a owl:Class ;
    rdfs:label "Herrschaftsnahe Verwaltungs- und Hofämter"@de ;
    rdfs:subClassOf :Weltliches_Amt ;
    skos:definition "Herrschaftsnahe Verwaltungs- und Hofämter sind weltliche Ämter, die im Umfeld eines Herrschaftsträgers, Hofes oder Herrschaftsverbandes Verwaltungs-, Beratungs-, Kanzlei-, Finanz- oder Repräsentationsaufgaben wahrnehmen."@de .

:Herrschaftstraeger a owl:Class ;
    rdfs:label "Herrschaftsträger"@de ;
    rdfs:subClassOf :Weltliches_Amt ;
    skos:definition "Ein Herrschaftsträger ist eine Person, die aufgrund von Amt, Rang oder dynastischer Stellung weltliche Herrschaft über ein Territorium ausübt."@de,
        "Ein Herrschaftsträger ist eine Person, die aufgrund von Amt, Rang oder dynastischer Stellung weltliche Herrschaft über ein Territorium, eine politische Gemeinschaft oder einen Herrschaftsverband ausübt oder beansprucht."@de .

:Koenig a owl:Class ;
    rdfs:label "König"@de ;
    :stringInRGX "rex"@la ;
    rdfs:subClassOf :Herrschaftstraeger ;
    skos:definition "Ein König ist ein Herrschaftsträger, der ein Königreich regiert. Vgl. Thomas, „König, Königtum“, in: LexMA 5, Sp. 1306–1309."@de .

:RG-Strukturelement a owl:Class ;
    rdfs:label "RG-Strukturelement"@de ;
    skos:definition "Ein RG-Strukturelement ist eine größere Gliederungseinheit des Repertorium Germanicum, etwa eine Petentenvita, die aus weiteren Bestandteilen wie Kopf und Regest oder Regesten bestehen kann."@de ;
    skos:editorialNote "Die Klasse dient dazu, Ereignisse über RG-ID und RG-Stellenverweis im Repertorium Germanicum sowie über den Quellenbeleg in der päpstlichen Überlieferung zu verankern und damit geschichtswissenschaftlich nachvollziehbar zu machen."@de .

:Statut a owl:Class ;
    rdfs:label "Statut"@de ;
    :stringInRG "statut."^^xsd:string ;
    :stringInRGX "statutis"@la ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Rechtliche Bestimmungen; i. d. R. in einer Non-Obstanz- oder Derogationsformel verpackt. Derogation v.a. in RG 8."@de ;
    skos:example "RG VI 02001: […] n. o. statutis 15. apr. 1451 S 453 135vs."@la,
        "RG VIII 00119: […] c. derog. statutis eccl. s. Petri de optando […]"@la,
        """cassatio statutum:

RG III 00031: […] cass. statutum Bonif. IX. de receptione mulierum penitentium […]"""@la,
        """derogatio regularum:

RG VIII 00123: […] c. derog. reg. […]"""@la,
        """derogatio statutum:

RG V 00396: […] de ref. c. derog. statut. […]"""@la .

:Akteur a owl:Class ;
    rdfs:label "Akteur"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Ein Akteur ist eine Person, Personengruppe oder Institution, der die Fähigkeit zugeschrieben wird, absichtliche Handlungen auszuführen."@en ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E39_Actor> .

:Institution a owl:Class ;
    rdfs:label "Institution"@de ;
    rdfs:subClassOf :Akteur ;
    skos:definition "Eine Institution ist eine dauerhaft bestehende, rechtlich oder normativ gefasste organisatorische Einheit mit kirchlichem oder weltlichem Charakter, die soziale, religiöse oder politische Aufgaben erfüllt und als Akteur auftreten kann."@de ;
    skos:editorialNote "Institutionen können im Modell als Akteure auftreten; im RG-Kontext betrifft dies vor allem Kirchen, Stifte und Klöster. Sie werden als georeferenzierbare Entitäten behandelt, da sie nicht lediglich abstrakte Konzepte darstellen, sondern an konkrete Orte gebunden sind. Personen können über ein Amt einer Institution zugeordnet und dadurch räumlich verortet werden; im RG können einzelne Glieder dieser Beziehungskette, insbesondere Amt oder Institution, jedoch fehlen."@de .

:Kirchliche_Institution a owl:Class ;
    rdfs:label "Kirchliche Institution"@de ;
    rdfs:subClassOf :Institution ;
    skos:definition "Eine kirchliche Institution ist eine Institution innerhalb der christlichen Kirche, die einem geistlichen Zweck dient."@de .

:Klosteramt_Leitung a owl:Class ;
    rdfs:label "Klosteramt Leitung"@de ;
    rdfs:subClassOf :Klosteramt ;
    skos:definition "Der Sammelbegriff Klosteramt Leitung umfasst Klosterämter mit Leitungsfunktion"@de .

:Sozialer_Stand a owl:Class ;
    rdfs:label "Sozialer Stand"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Ein sozialer Stand ist ein dauerhaft bestehender gesellschaftlicher Status einer Person, der typischerweise erblich geprägt ist und mit bestimmten Rechten, Pflichten oder sozialen Erwartungen verbunden sein kann."@de .

:Waehrung a owl:Class ;
    rdfs:label "Währung"@de ;
    skos:definition "Eine Währung ist eine Einheit eines von einer Verwaltungsbehörde oder Gemeinschaft getragenen Währungssystems, in der Geldbeträge angegeben werden können."@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E98_Currency> .

:Funktion a owl:Class ;
    rdfs:label "Funktion"@de ;
    skos:definition "Eine Funktion ist eine institutionalisierte Aufgabe oder Zuständigkeit, die einer Person, Personengruppe oder Institution zugeschrieben wird, ohne ein Amt im engeren Sinne zu sein."@de .

:Herzog a owl:Class ;
    rdfs:label "Herzog"@de ;
    :stringInRGX "dux"@la ;
    rdfs:subClassOf :Herrschaftstraeger,
        :Sozialer_Stand ;
    skos:definition "Ein Herzog ist ein Inhaber provinzialer Herrschaftsgewalt unterhalb der Königsebene, vornehmlich, aber nicht ausschließlich im Frankenreich und in seinen Nachfolgestaaten. Vgl. H.-W. Goetz, „Herzog, Herzogtum“, in: LexMA 4, Sp. 2189–2193."@de ;
    skos:editorialNote "Wenn kein Herrschaftsgebiet zum Titel genannt wird, fassen wir es als Angabe zum sozialen Stand auf; wenn ein Herrschaftsgebiet genannt wird, als Weltliches Amt."@de .

:Person_zahlt_Geld_an_Kammer a owl:Class ;
    rdfs:label "Person zahlt Geld an Kammer"@de ;
    rdfs:subClassOf :Geldzahlung ;
    skos:definition "Person zahlt Geld an Kammer bezeichnet einen Zahlungsvorgang, bei dem eine Person Geld an die päpstliche Kammer als Stellvertreterin des Papstes entrichtet (meist: solv.), wobei die Kammer bzw. der Papst meist implizit bleiben."@de ;
    skos:editorialNote """Wenn im Regest solv./sol. ohne nähere Angabe der Zahlungsart steht, dann ist der Activitytyp nur "Geldzahlung": solv. 209 fl. 1 iul. 1420 O 61 165r.

Von Interpretationen, die sich aus der Fundstelle ergeben könnten, ist erstmal abzusehen (z.B. Annatenregister, Servitia Minuta etc.)."""@de .

:Pfruende a owl:Class ;
    rdfs:label "Pfründe"@de ;
    rdfs:subClassOf :Beschreibungsgegenstand ;
    skos:definition "Eine Pfründe ist ein adressierbares kirchliches Amt, das in der Regel mit einer Einkunft versehen ist."@de ;
    skos:editorialNote """Properties für die Ausgestaltung der Modellierung von Pfründen:

1. Pfründe_X bezieht sich auf ein Kirchliches Amt
2. Pfründe_X bezieht sich auf eine Kirchliche Institution
3. Pfründe_X hat Status Pfründen Status Besetzung (Instanzen: besetzt, umstritten, gegenwärtig vakant, zukünftig vakant)
4. Pfründe_X hat Status Pfründen Status Einkommen (Instanzen: mit Präbende, ohne Präbende, mit Anwartschaft Präbende)
5. Pfründe_X hat Pfründenpflicht Pfründenpflicht (Unterklassen: Residenzpflicht, Sinekure, Seelsorge, Besuchspflicht Papst)
6. Pfründe_X hat Pfründenwert Pfründenschätzwert
7. Pfründe_X wird besetzt durch eine Person mit der Personenzuschreibung Kollator
8. Pfründe_X hat Diözesanzugehörigkeit Diözese (nur in bestimmten Fällen, siehe editorialNote)"""@de,
        """Zur Pfründe gehören:
- immer: Kirchliches Amt oder das Wort "beneficium"
- meist ergänzt durch: Kirchliche Institution (ggf. mit Verschachtelung, i.d.R. mit Patrozinium); an der Kirchlichen Institution hängt wieder ein Ort; an dem Ort wiederum eine Diözese
- teilweise fehlen Kirchliche Institution und Ort: dann wird die Property "hat Diözesanzugehörigkeit" direkt an die Pfründe modelliert
- manchmal ergänzt durch: Kollator.

Das Label "Pfründe" wird demnach für jedes Kirchliche Amt und für jede Instanz des Begriffes Benefizium (benef., beneficium, beneficia etc.) vergeben. Gibt es darüber hinaus weitere, spezifizierende Angaben (Kirchliche Institution, Ort, Diözese), werden diese ebenfalls in das Label "Pfründe" miteinbezogen:

Beispiel 1: 
Adam Jngenhuls cler. Colon. de benef. Leod. dioc. 10 ian. 1431 S 264 106v.

- [benef. Leod. dioc.] Pfründe

Beispiel 2: 
Achacius de Tierna vic. par. eccl. s. Stephani in Kuchpergh supra Wragam Patav. dioc. prov. si neutri de can. et preb. Patav. vac. p. o. Symonis Sigenhaimer sup. quib. litig. contra Johannem de Hamelburgh presb. coram Johanne Sindra officiali Patav. 29 apr. 1423 L 235 105v.

- [vic. par. eccl. s. Stephani in Kuchpergh supra Wragam Patav. dioc.] Pfründe
- [vic.] Kirchliches_Amt
- [par. eccl. s. Stephani] Kirchliche Institution, Patrozinium
- [in Kuchpergh supra Wragam Patav. dioc.] Ort, Diözese

Stünde im Beispiel nur vic. würde wie folgt getaggt werden:

- [vic.] Kirchliches_Amt; Pfründe"""@de,
        "Achtung: In Fällen wie \"can. sub expect. preb. Nuemburg. necnon s. Severi Erforden.\" sind zwei Pfründen als Entitäten anzulegen, auch wenn hier nur einmal \"can. sub expect. preb.\" steht. \"necnon\" bedeutet \"et\" (=und)."@la .

:Kuriale_Ueberlieferungseinheit a owl:Class ;
    rdfs:label "Kuriale Überlieferungseinheit"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Eine kuriale Überlieferungseinheit ist eine Informationseinheit, die eine konkrete Einheit der Überlieferung von Schriftgut der päpstlichen Kurie repräsentiert."@de ;
    skos:editorialNote """Hier sind nur die häufigsten kurialen Überlieferungseinheiten aufgelistet. Siehe dazu RG II: "Andere selten zitierte Quellen werden mit Archiv- oder Bibliothekssignaturen zitiert, die ohne weiteres verständlich sind."

Literatur für die Definitionen:

Diener, Hermann, Die großen Registerserien im Vatikanischen Archiv (1378-1523). Hinweise und Hilfsmittel zu ihrer Benutzung und Auswertung, in: Quellen und Forschungen aus italienischen Archiven und Bibliotheken 51, Tübingen 1972.

Fink, Karl August, Das Vatikanische Archiv. Einführung in die Bestände und ihre Erforschung unter besonderer Berücksichtigung der deutschen Geschichte, Rom u.a. 1943."""@de .

:Vakanzgrund a owl:Class ;
    rdfs:label "Vakanzgrund"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Ein Vakanzgrund ist der Grund, aus dem eine Pfründe frei geworden ist (vac.) oder frei werden wird (vacat.)."@de .

:Ort a owl:Class ;
    rdfs:label "Ort"@de ;
    :stringInRGX "Butzowen."@la,
        "Ruppin"@la ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Ein Ort ist eine räumlich bestimmbare Einheit, die als Bezugspunkt für Personen, Institutionen, Ämter, Rechte oder Ereignisse dienen kann und administrative, kirchliche, politische oder siedlungsbezogene Räume umfasst."@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E53_Place> ;
    skos:example "Berlin"@de,
        "Diözese Magdeburg"@de,
        "Grafschaft Ruppin"@de .

:Kirchliches_Amt a owl:Class ;
    rdfs:label "Kirchliches Amt"@de ;
    rdfs:subClassOf :Amt ;
    skos:definition "Ein kirchliches Amt ist eine offizielle Stellung oder Funktion, die eine Person innerhalb der römisch-katholischen Kirche einnahm. Ein kirchliches Amt kann als Ehrenamt (z. B. Senior in einem Kollegiatsstift) ausgeübt werden oder mit Einnahmen verbunden sein (z. B. Propst in einem Kollegiatsstift)."@de .

:Ereignis a owl:Class ;
    rdfs:label "Ereignis"@de ;
    skos:definition "Ein Ereignis ist ein klar abgegrenzter, in sich kohärenter Prozess oder eine Interaktion."@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E5_Event>,
        "Zu den Ereignissen gehört die Angabe des jeweiligen RG-Strukturelements (Kopf oder Regest), in dem es auftritt (vgl. Object Property: \"ist zentrales Ereignis in\" oder \"ist nachgeordnetes Ereignis in\")."@de .

:Orden a owl:Class ;
    rdfs:label "Orden"@de ;
    rdfs:subClassOf owl:Thing ;
    skos:definition "Ein Orden ist eine kirchliche Gemeinschaft, deren Mitglieder durch Ordensgelübde, insbesondere Gehorsam, Armut und Keuschheit, an eine gemeinsame religiöse Lebensform gebunden sind. Er ist von Stiften und anderen kirchlichen Gemeinschaften wie Kalandsbruderschaften abzugrenzen, deren Mitglieder kein Ordensgelübde ablegen und Privatbesitz haben dürfen."@de .

:hat_Beteiligten a owl:ObjectProperty ;
    rdfs:label "hat Beteiligten"@de,
        "had participant"@en ;
    rdfs:domain :Ereignis ;
    rdfs:range :Akteur ;
    rdfs:subPropertyOf owl:topObjectProperty ;
    skos:definition "Diese Property ermöglicht die Untertypisierung von CIDOC-CRM-Entitäten – als Form der Spezialisierung – durch die Verwendung einer terminologischen Hierarchie oder eines Thesaurus. \"This property describes the active or passive participation of instances of E39 Actors in an instance of E5 Event. […]\" (CIDOC)"@en ;
    skos:editorialNote "http://www.cidoc-crm.org/cidoc-crm/P11_had_participant"@en .

:Universitaet a owl:Class ;
    rdfs:label "Universität"@de ;
    :stringInRG "stud."@la,
        "stud. univ."@la,
        "univ."@la,
        "univ. stud."@la,
        "univers."@la ;
    :stringInRGX "universitas"@la ;
    rdfs:subClassOf :Institution ;
    skos:definition "Eine Universität ist eine kirchlich oder weltlich verfasste Bildungseinrichtung, an der mehrere Fächer gelehrt und studiert werden und akademische Grade erworben werden können."@de ;
    skos:editorialNote """1. Vgl. Individuals für die einzelnen im RG vorkommenden Universitäten. 
2. Die Abkürzung univ. ist mit Vorsicht zu behandeln, da sie nicht nur für „Universität“, sondern auch für die Gesamtheit der Bürger eines Ortes stehen kann, etwa universitas civium, universitas civitatis oder universitas ville. 
3. In einigen Fällen kann auch stud. bzw. studium eine Universität bezeichnen; vgl. Abkürzungen RG."""@de .

:Kuriales_Amt a owl:Class ;
    rdfs:label "Kuriales Amt"@de ;
    rdfs:subClassOf :Amt ;
    skos:definition "Ein kuriales Amt ist eine offizielle Stellung oder Funktion, die eine Person an der römischen Kurie einnahm."@de .

:Gnadenerweis a owl:Class ;
    rdfs:label "Gnadenerweis"@de ;
    rdfs:subClassOf :Ereignis ;
    skos:definition "Ein Gnadenerweis ist eine einer Person durch den Papst gewährte Gnade, die meist in Form eines Gnadenbriefes beurkundet wird und als Original, Abschrift in kurialen Überlieferungseinheiten oder in lokaler Überlieferung erhalten sein kann."@la ;
    skos:editorialNote """Triple: Der Papst erteilt einen Gnadenerweis zugunsten einer Person. 

In der Regel geschieht der Gnadenerweis als Reaktion auf eine an den Papst gerichtete Supplik.

Ein Gnadenerweis ergeht meist in der Form eines Gnadenbriefes (littera); ausnahmsweise gilt die Gnade durch eine direkte päpstliche Unterschrift auf der Supplik (sola signatura). 

In vielen Fällen wurde die Supplik zwar genehmigt, aber kein Brief ausgestellt: "Die Logik der kurialen Abläufe lässt erwarten, dass der pfründensuchende Kleriker, der erfolgreich suppliziert hatte, folgerichtig auch den Schritt zur littera tat. In der Praxis war dies freilich keineswegs immer der Fall und die genehmigte Supplik blieb folgenlos. […] Der Grund für das Ausbleiben der littera ist darin zu suchen, dass das Interesse des Petenten erlahmte, weil er die hohen Kosten des Verfahrens im Anschluss an die Supplikation scheute und angesichts des knappen Angebots an Pfründen und der großen Nachfrage seine Chancen auf Durchsetzung seines Anspruchs für zu gering erachtete." (RG 10, Textband 1/1, S. XIII)."""@de .

:Titelkirche a owl:Class ;
    rdfs:label "Titelkirche"@de ;
    rdfs:subClassOf :Kirche ;
    skos:definition "Eine Titelkirche ist eine Kirche, die einem Kardinal bei seiner Erhebung zugewiesen wird und ihn als Kardinalbischof, Kardinalpriester oder Kardinaldiakon mit einer bestimmten römischen Kirche verbindet. Die Zahl der Titelkirchen ist begrenzt."@de ;
    skos:editorialNote "Man erkennt sie v.a. daran, dass in ihrer Nähe im Regest ein Kardinal genannt wird (ep. card., presb. card., diac. card.)."@de ;
    skos:example "RG V 00238: Andreas Bustet (Bustede, Bubstet, Budsted, Butstet) (de Erfordia) fam. Johannis [de Ruppescissa] tit. s. Laurentii in Lucina presb. card. ( supplic. ) olim fam. quond. Johannis [de Ruppescissa] card. Rothomagen.: de lic. resign. vicar. in eccl. Hildesem. (4 m. arg. ) 5. sept. 1437 S 340 11vs."@la .

:Bestaende_aus_Rom a owl:Class ;
    rdfs:label "Bestände aus Rom"@de ;
    rdfs:subClassOf :Kuriale_Ueberlieferungseinheit ;
    skos:definition "Bestände aus Rom ist ein Übergriff für kuriale Überlieferungseinheiten, die aktuell in Rom aufbewahrt werden."@de .

:Person a owl:Class ;
    rdfs:label "Person"@de ;
    :stringInRGX "Henricus Leubing"@la,
        "uxor"@la ;
    rdfs:subClassOf :Akteur ;
    skos:definition "Eine Person ist ein Mensch, der lebt oder von dem angenommen wird, dass er gelebt hat."@de ;
    skos:editorialNote <http://www.cidoc-crm.org/cidoc-crm/E21_Person>,
        """Das Tag „Person“ wird für alle Namen und Namensformen vergeben, die eine einzelne Person referenzieren, einschließlich verschiedener Kombinationen und Namensbestandteile wie de. Wenn kein Name genannt ist, können auch Nomen, die eine Person bezeichnen, als „Person“ annotiert werden, etwa dux Austrie. Im RG konstituiert sich eine Person meist aus der Kombination von Vorname und Familienname, etwa Albertus Scriptoris (RG 5/163), kann aber auch nur durch einen Namensteil referenziert sein, etwa Albertus (RG 2/2). Zur Disambiguierung können weitere Informationen wie sozialer Stand, Pfründe, Diözese, Datum oder RG-externe Quellen herangezogen werden, etwa Albertus dux Austrie ... 16 oct. 1389 (RG 5/163); häufig bleibt eine eindeutige Identifikation jedoch nicht möglich. Implizite Referenzen auf Personen, etwa durch Pronomen, kommen ebenfalls vor.

Für jede Person werden die folgenden Properties verwendet; wenn die notwendigen Informationen im Text nicht zu finden sind, dann muss die Range "Information fehlt" vergeben werden:

1. Person_X hat Namen "string"
2. Person_X hat Vornamen "string"
3. Person_X hat Familiennamen "string"
4. Person_X hat Namenszusatz "string\""""@de ;
    skos:example "\"explizit\": RG V 09440: Wilhelm Waghet"@la,
        "\"implizit\" uxor: RG IV 00045: Adulphus de Lohusen domic. Colon. et uxor alt. port. 6 ian. 1423 L 237 60r."@la .

:Dioezese a owl:Class ;
    rdfs:label "Diözese"@de ;
    :stringInRG "dioc."@la ;
    rdfs:subClassOf :Ort ;
    skos:altLabel "Bistum"@de ;
    skos:definition "Eine Diözese ist ein kirchlicher Verwaltungsbezirk, der in der Westkirche in der Regel einem Bischof untersteht, Teil einer Kirchenprovinz sein kann und im Inneren durch nachgeordnete kirchliche Strukturen wie Archidiakonate, Pfarrkirchen und weitere Diözesanämter gegliedert sein kann. Vgl. K. Pennington, „Bistum“, in: LexMA 2, Sp. 251–253."@de .

:Beschreibungsgegenstand a owl:Class ;
    rdfs:label "Beschreibungsgegenstand"@de ;
    skos:definition "Vorläufige Sammlung von Begrifflichkeiten, die mehr oder weniger häufig im RG vorkommen. Enthält materielle Objekte, Ereignisse, Rechtsakte, abstrakte Konzepte u.Ä."@de .
````
