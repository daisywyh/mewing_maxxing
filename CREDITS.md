# Credits and licences

Third-party material in this repo and in the standalone `MogOff.toe` / `MogOff.tox` (which embed `assets/`).

## Museum 3D models (`assets/museum/`)

All 30 models are by **[The British Museum](https://sketchfab.com/britishmuseum)** on Sketchfab and licensed under
**[CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/)** (Attribution-NonCommercial-ShareAlike).
The author and licence of each model below were checked against its Sketchfab page (Sketchfab API, `license` and `user` fields).
For the 9 user-uploaded GLBs, the source page, author and licence embedded in each GLB (`asset.extras`) also match.

**Changes made:** converted from GLB to OBJ, decimated to about 20k triangles, re-centred, scaled and rotated, and textures baked to one 512 px JPEG
(`tools/convert_museum.py`). Derived maps in `assets/museum/swirl/` and `assets/museum/head/` wrap each model's surface onto the mewing head
(`tools/swirl_maps.py`). As adaptations, these files and the standalone `MogOff.toe` / `MogOff.tox` that embed them are shared under the same
CC BY-NC-SA 4.0 licence, and **may not be used commercially**.

| id | Title (source) | Author | Licence | Added via |
| --- | --- | --- | --- | --- |
| jennings_dog | [The Jennings Dog](https://sketchfab.com/3d-models/the-jennings-dog-a3b10c4681e34440aa61ea2c9a80c233) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | user upload |
| roy_priest | [A statue of Roy, High Priest of Amun](https://sketchfab.com/3d-models/a-statue-of-roy-high-priest-of-amun-55fc3feb375842779c07c2a9b4b9f5ea) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | user upload |
| lewis_queen | [A queen from the Lewis chessmen](https://sketchfab.com/3d-models/a-queen-from-the-lewis-chessmen-af096aa7ca934f84b6d64c89a8e312d4) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | user upload |
| lewis_king | [A king from the Lewis chessmen](https://sketchfab.com/3d-models/a-king-from-the-lewis-chessmen-504da084a1cd47f3af2aea97280d3fee) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | user upload |
| zeus | [Colossal marble bust of Zeus](https://sketchfab.com/3d-models/colossal-marble-bust-of-zeus-9246efe1279543a784a08be62e6b96a8) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | user upload |
| amenemhat | [Granite head of Amenemhat III](https://sketchfab.com/3d-models/granite-head-of-amenemhat-iii-64d0b7662b59417986e9d693624de97a) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | user upload |
| xiuhcoatl | [Stone figure of Xiuhcoatl (Fire Serpent)](https://sketchfab.com/3d-models/stone-figure-of-xiuhcoatl-fire-serpent-eb247f805b204de384fa75cdf9781ff8) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | user upload |
| horus_falcon | [Horus (Falcon)](https://sketchfab.com/3d-models/horus-falcon-f16eb0a359aa4354af848744c6916c87) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | user upload |
| hoa_hakananaia | [Hoa Hakananai'a](https://sketchfab.com/3d-models/hoa-hakananaia-752e69d34933438d8230ac829d22300e) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | user upload |
| rosetta_stone | [The Rosetta Stone](https://sketchfab.com/3d-models/the-rosetta-stone-1e03509704a3490e99a173e53b93e282) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| younger_memnon | [Statue of Ramesses II, the 'Younger Memnon'](https://sketchfab.com/3d-models/statue-of-ramesses-ii-the-younger-memnon-42cc89bb3fd840d7b0356bd536379a92) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| antinous | [Antinous](https://sketchfab.com/3d-models/antinous-62886082c3b144d18ca516b396cf29f5) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| amenhotep | [Seated statue of Amenhotep III](https://sketchfab.com/3d-models/seated-statue-of-amenhotep-iii-53bbed1b8c034cb5ba4f719b5a98e771) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| jericho_skull | [The Jericho Skull](https://sketchfab.com/3d-models/the-jericho-skull-bdcf4843e0964da2931aa7ab1fc1b99d) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| sekhmet | [Sekhmet](https://sketchfab.com/3d-models/sekhmet-ec3713c4fc63498d933e6403b0180109) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| perikles | [Bust of Perikles](https://sketchfab.com/3d-models/bust-of-perikles-36ab82f3407e4c31a1373182e6b077ca) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| marcus_aurelius | [Marcus Aurelius](https://sketchfab.com/3d-models/marcus-aurelius-36fd581851294110a7eda08ec2a20748) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| alexander | [Alexander](https://sketchfab.com/3d-models/alexander-39505bba2c5247eb943b5cde253bf495) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| buddha | [Buddha Preaching](https://sketchfab.com/3d-models/buddha-preaching-478175eaaebf413ebf9631783d229b8b) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| gladiator_helmet | [Gladiator helmet](https://sketchfab.com/3d-models/gladiator-helmet-71ad17cd1a874c26b84d2ab502628811) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| scarab | [Monumental diorite scarab beetle](https://sketchfab.com/3d-models/monumental-diorite-scarab-beetle-d9490735e1124c2e8ef18f32163fdbf5) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| idrimi | [Statue of Idrimi, king of Alalakh](https://sketchfab.com/3d-models/statue-of-idrimi-king-of-alalakh-cc454db8aafc4640926db2948a93176d) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| nandi_bull | [Granite figure of a Nandi bull](https://sketchfab.com/3d-models/granite-figure-of-a-nandi-bull-d36e6cbac4d04030a62362f23623fd85) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| septimius_severus | [Septimius Severus](https://sketchfab.com/3d-models/septimius-severus-dac0123f25ab47228321b8abe4129ab1) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| taweret | [Breccia statue of Taweret](https://sketchfab.com/3d-models/breccia-statue-of-taweret-8a74dbb15f5d452e98c6c746983c46f0) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| asclepius | [Statue of Asclepius](https://sketchfab.com/3d-models/statue-of-asclepius-8c7150eddf4a48acab80dcd2fc309193) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| ram_of_amun | [Statue of the ram of Amun](https://sketchfab.com/3d-models/statue-of-the-ram-of-amun-35d49b6d599045d6ba1dd41999b0012e) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| pharaoh_head | [Head of a 19th Dynasty Pharoah](https://sketchfab.com/3d-models/head-of-a-19th-dynasty-pharoah-245cec225bc140879671735c9d12f095) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| lewis_bishop | [A bishop from the Lewis chessmen](https://sketchfab.com/3d-models/a-bishop-from-the-lewis-chessmen-6ae2fda4faab4929b92816edd5778e4f) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |
| nereid_lion | [Nereid monument lion](https://sketchfab.com/3d-models/nereid-monument-lion-bb41d9410d134d82b11f6366990adc48) | [The British Museum](https://sketchfab.com/britishmuseum) | [CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/) | `british_museum/sketchfab_library.py` |

## Font

`assets/ring/fonts/RussoOne-Regular.ttf`: **Russo One** by Jovanny Lemonad, [SIL Open Font License 1.1](assets/ring/fonts/OFL.txt)
(licence text from [google/fonts](https://github.com/google/fonts/tree/main/ofl/russoone)).

## Material without third-party licence data

- `assets/face/` mewing head: generated from `mewingmodel-reduced.glb`, which the project owner supplied. No source or licence metadata.
- `assets/catalogue/`: cutouts extracted from the project's catalogue PDF, which the project owner supplied. No source or licence metadata.
