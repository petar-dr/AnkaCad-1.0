# AnkaCad 1.0

FreeCAD workbench za projektovanje nameštaja. Interfejs je na srpskom. Mere su u milimetrima.

Workbench se učitava iz ovog foldera. Posle izmene `Init.py`, `InitGui.py` ili već uvezenog modula potreban je potpuni restart FreeCAD-a.

## Korišćenje

1. **Kreiraj projekat.** Obavezni su naziv, materijal korpusa i materijal frontova. Ako je upisana pozicija, dokument se zove `naziv_pozicija`, inače samo naziv. Podešavanja projekta se ne prikazuju u stablu modela.
2. Kad su ta tri polja sačuvana, na traci ostaju **Element**, **Korpus**, **Vrata**, **Lista elemenata**, **Podešavanja** i **Reset**. Dok projekat nije popunjen, na traci je samo **Kreiraj projekat**.
3. Desni dok **Projekat** deli visinu sa Tasks karticom. Vidljiv je samo kad projekat postoji.
4. **Element** pravi ploču: dužina, širina, materijal i kant K1–K4. Oznake idu redom E1, E2, …
5. Desni klik na element nudi **Izmeni element**, na vrata **Izmeni vrata**, a na korpus **Izmeni korpus**. Otvara se isti prozor kao pri kreiranju, popunjen trenutnim vrednostima. Ploča koja pripada korpusu nudi obe stavke.
6. **Vrata** se montiraju na izabrani korpus. Više korpusa možeš izabrati ako se dodiruju, jedan pored drugog ili jedan na drugom. Materijal je podrazumevano materijal frontova, a može da se zameni materijalom korpusa ili dodatnim materijalom projekta. **Smer otvaranja** je **Leva** ili **Desna**. Na prednjoj strani leva vrata imaju dve linije od gornjeg i donjeg levog ugla do sredine desne strane, a desna vrata od gornjeg i donjeg desnog ugla do sredine leve strane. **Pun preklop** je podrazumevani: korpus se po dubini skraćuje za debljinu vrata i rastojanje do vrata, podrazumevano 2 mm. **Upadajuća** su u ravni sa korpusom i korpus se ne skraćuje. Mere se računaju od unutrašnjih ivica, umanjene za zazor od 3 mm sa svake strane, i ne mogu biti veće od unutrašnjeg otvora. Zazori levo, desno, dole i gore smanjuju vrata kad su u plusu, a povećavaju ih kad su u minusu. Prozor ima meni **Osnovno** i **Šarke**. Naziv vrata se upisuje na **Osnovno** i može da se izmeni. Podrazumevani naziv je Vrata1, Vrata2, … Rupe za šarke su sa unutrašnje strane, uz ivicu otvaranja: leva vrata levo, desna desno. Podrazumevano su dve šarke. U grupi **Dimenzije rupe šarke** su diametar 35 mm, dubina rupe šarke 13 mm i 4 mm od ivice do rupe. Rastojanja kreću od gornje ivice: šarka 1 je gore, pa nadole. Od gornje i donje ivice do ose rupe je 100 mm, a ostala rastojanja se dele jednako. Rastojanja su celi milimetri. Kućica uključena računa rastojanje, isključena ga upisuje. Crtež prikazuje rupe i razmake od osa, i menja se sa brojem šarki.
7. **Kreiraj sklop** je u kontekstnom meniju (stablo i 3D prikaz) i u meniju workbencha. Treba izabrati bar dva elementa koja se dodiruju. Predloženo ime je S1, S2, … i može da se izmeni. Pomeranje sklopa pomera sve elemente. Gabaritne mere su **Width**, **Depth** i **Height**: dužina i širina ploča duž te ose rastu srazmerno, debljina ostaje.
8. **Lista elemenata** je modalni prozor sa tabelom. Kant se piše kao `22/1`, a ako se šifra kanta razlikuje od materijala elementa, šifra je u redu ispod. Širina trake je debljina ploče plus 4 mm.
9. **Podešavanja** otvara dijalog sa menijem **Materijali**, **Kantovanje** i **Vrata**. Materijali prikazuje lokalni katalog i može da ga osveži sa API-ja. Sličice su u `data/thumbs`. Kantovanje podešava prikaz, boju i debljine kant traka. Vrata prikazuje ili sakriva linije smera otvaranja.
10. **Reset** ponovo pokreće FreeCAD.

Dodatni materijal projekta ne može biti isti kao materijal korpusa ili frontova. Materijal kanta može da bude materijal elementa ili neki od materijala upisanih u projekat, i prikazuje se tek kad je traka izabrana.

## Struktura

| Folder | Uloga |
| --- | --- |
| `ankacad/core` | Pravila bez FreeCAD-a i Qt-a: projekat, ploča, kant, krojna lista, sklop, katalog |
| `ankacad/objects` | FreeCAD objekti: projekat, telo ploče, `App::Part` sklopa |
| `ankacad/gui` | Dijalozi, dok, traka i komande |
| `data` | `materijali.json`, `kant.json`, sličice |
| `tests/core` | Testovi jezgra, bez FreeCAD-a |

Identifikatori u kodu su na engleskom, natpisi u interfejsu na srpskom. Uvlačenje je četiri razmaka.

## Testovi

Iz ovog foldera:

```bash
python3 -m unittest
```
