# Third-party data

The reservation of rights in LICENSE does not cover data published by others. There are two
groups: the networks of the catalogue, each with a recorded licence, and six small networks
from the literature, for five of which no licence is known.

## Networks of the catalogue

Every network of `harness/sizes/catalogue/`, whether as a source file mirrored in the
`sized-sources` release, a fixture (`real_small_*` and the sized tier) or a test input built
from such a file, remains under its own licence:

- Each network's licence, attribution, citation and required notices are recorded in its
  catalogue entry, `harness/sizes/catalogue/entries/<id>.yaml` (fields under `licence`,
  described in `harness/sizes/catalogue/SCHEMA.md`), with the page that states the licence
  and the exact words quoted from it.
- `harness/sizes/catalogue/CATALOGUE.md` lists every network with its licence.
- The `sized-sources` release carries `LICENCES.txt` beside the files: the attribution and
  licence notice of every network published there.
- Files derived from a share-alike source (ODbL: OpenFlights, OpenStreetMap) are made
  available under that same licence, with its notice.

Of the catalogue, only networks whose licence permits redistribution are mirrored or committed
(status `adopted`). Where a licence attaches conditions to works derived from the data, those
conditions apply to them as that licence states.

### Open points

- BioGRID (`real_mid_biogrid_pombe`, `real_large_biogrid_yeast`, `real_xlarge_biogrid_all`) is
  under the MIT License by its download page, which links a `LICENSE.txt` of 1,094 bytes. The
  MIT License asks that its copyright line and permission text travel with every copy. The
  notice carries the permission text; the copyright line has not been read from that file yet,
  and the notice says so instead of supplying one.
- The Copenhagen Networks Study (`real_mid_copenhagen`) is under the MIT License by the
  DataCite record of its DOI. The answer of figshare's own interface kept with the evidence has
  an empty licence field, and neither gives a copyright line; the notice names the four authors
  and the year of the record instead.

## Classic networks from the literature

These are committed as small edge lists. The article or book each comes from was not consulted
to make the file: the rows are, in number and order, the ones NetworkX 3.7 builds
(`networkx.karate_club_graph` and so on, checked on 25 December 2026), whose BSD licence is that
of its code and says nothing of the data. "Not known" means that no statement by the holder of
the rights was found, neither a permission nor a refusal.

| Fixture | Origin | Address | Licence | Transformation |
|---|---|---|---|---|
| `karate` | W. W. Zachary, An information flow model for conflict and fission in small groups, Journal of Anthropological Research 33 (1977) | [doi:10.1086/jar.33.4.3629752](https://doi.org/10.1086/jar.33.4.3629752) | not known | members numbered from 0; the 78 ties without the strengths that NetworkX also carries |
| `les_miserables` | D. E. Knuth, The Stanford GraphBase (1993), file `jean.dat` | [mirror of the GraphBase](https://github.com/ascherer/sgb) | copyright 1993 Stanford University; may be freely copied and distributed unchanged, and changed only under a new name and clearly identified as not part of the GraphBase | see below |
| `davis_twomode`, `southern_women` | A. Davis, B. B. Gardner and M. R. Gardner, Deep South, University of Chicago Press (1941) | a book, no address | not known | 18 women numbered 0 to 17 and 14 events 18 to 31, 89 attendances; the two fixtures have the same edges, and only the first records the two modes |
| `florentine` | R. L. Breiger and P. E. Pattison, Cumulated social roles, Social Networks 8 (1986); see also Padgett and Ansell (1993) | [doi:10.1016/0378-8733(86)90006-7](https://doi.org/10.1016/0378-8733(86)90006-7) | not known | the 20 marriage ties of 15 families, numbered from 0; the family without a tie is left out |
| `kite` | D. Krackhardt, Assessing the political landscape, Administrative Science Quarterly 35 (1990) | [doi:10.2307/2393394](https://doi.org/10.2307/2393394) | not known | 10 nodes numbered from 0, 18 ties |
| `fixtures-extra/jemaah_islamiyah` | S. Koschade, A social network analysis of Jemaah Islamiyah, Studies in Conflict & Terrorism 29 (2006), tables 1 and 2 | [doi:10.1080/10576100600798418](https://doi.org/10.1080/10576100600798418) | of the article's tables: not known; the matrices were taken from the R package homophily, which is under GPL-3 | matrices written as edge lists; one blank cell filled from its mirror cell (the directory's README) |

`les_miserables` is not part of the Stanford GraphBase. It is a changed form of the data in
`jean.dat`, under another name: 77 characters numbered from 0, one edge for each pair that
appears together, with the number of chapters they share as its weight.
