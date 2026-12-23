# Photo sources

The photos of the size study ship with [scikit-image](https://scikit-image.org) and
[scikit-learn](https://scikit-learn.org) and are loaded from the installed packages. The
figures show 8-bit luma versions, centre-cropped to a multiple of 64 pixels and reduced in
size. The browser demo contains grey versions of `camera`, `rocket`, `coffee` and `retina`
([`samples.js`](demo/samples.js)).

| photo | package | content | original size | source | licence |
|---|---|---|---|---|---|
| retina | scikit-image | fundus photograph | 1411 × 1411 | Wikimedia Commons, M. Häggström | CC0 1.0 |
| hubble_deep_field | scikit-image | Hubble deep field | 1000 × 872 | NASA / HubbleSite | public domain |
| cell | scikit-image | quantitative phase image of a cell | 550 × 660 | scikit-image sample data | CC0 |
| china | scikit-learn | temple and lake | 640 × 427 | danielbuechele, Flickr | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| flower | scikit-learn | dahlia | 640 × 427 | vultilion, Flickr | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| coffee | scikit-image | cup of coffee | 600 × 400 | R. Michetti | CC0 |
| rocket | scikit-image | launch pad | 640 × 427 | SpaceX | public domain |
| camera | scikit-image | photographer outdoors | 512 × 512 | L. Varshney | CC0 |
| chelsea | scikit-image | cat | 451 × 300 | S. van der Walt | CC0 |
| immunohistochemistry | scikit-image | stained tissue | 512 × 512 | Center for Microscopy And Molecular Imaging | no known restrictions |
| coins | scikit-image | coins | 384 × 303 | Brooklyn Museum | no known restrictions |
| clock | scikit-image | motion-blurred clock | 400 × 300 | S. van der Walt | public domain |
| moon | scikit-image | lunar surface | 512 × 512 | scikit-image sample data | public domain |
| brick | scikit-image | brick wall | 512 × 512 | CC0Textures | CC0 |
| grass | scikit-image | grass | 512 × 512 | linolafett, DeviantArt | CC0 |
| gravel | scikit-image | gravel | 512 × 512 | CC0Textures | CC0 |

`china` and `flower`: photos by danielbuechele and vultilion on Flickr, licensed under
CC BY 2.0, as distributed with scikit-learn (`sklearn/datasets/images/README.txt`); the
figures of this repository convert them to grey levels, crop and downscale them.

The `moon` sample is stored at twice its native resolution: every pixel row and every
pixel column appears twice. At full size half of its consecutive pixel rows are identical,
which is visible in its TSC statistics; the 1/2, 1/4 and 1/8 sizes do not have this
property.
