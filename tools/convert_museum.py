"""Convert the museum GLBs (user uploads, plus British Museum Sketchfab models
fetched by british_museum/sketchfab_library.py with stem <uid>/scene) to textured TouchDesigner OBJ assets."""

import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image
import pymeshlab
import trimesh


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets/museum'
TEXTURE_SIZE = 512
TARGET_FACES = 20_000
INDEX_COLUMNS = ('id', 'obj', 'tex', 'r', 'g', 'b', 'name', 'short', 'subtitle')
# HUD fighter name (readable from the floor) and subtitle with the rest.
SHORT_NAMES = {
    'jennings_dog': ('Jennings Dog', ''),
    'roy_priest': ('Roy', 'High Priest of Amun'),
    'lewis_queen': ('Lewis Queen', 'Lewis Chessmen'),
    'lewis_king': ('Lewis King', 'Lewis Chessmen'),
    'zeus': ('Zeus', 'Colossal Marble Bust'),
    'amenemhat': ('Amenemhat III', 'Granite Head'),
    'xiuhcoatl': ('Xiuhcoatl', 'Fire Serpent'),
    'horus_falcon': ('Horus Falcon', ''),
    'hoa_hakananaia': ("Hoa Hakananai'a", ''),
    'rosetta_stone': ('Rosetta Stone', ''),
    'younger_memnon': ('Ramesses II', 'Younger Memnon'),
    'antinous': ('Antinous', ''),
    'amenhotep': ('Amenhotep III', 'Seated Statue'),
    'jericho_skull': ('Jericho Skull', ''),
    'sekhmet': ('Sekhmet', ''),
    'perikles': ('Perikles', 'Bust'),
    'marcus_aurelius': ('Marcus Aurelius', ''),
    'alexander': ('Alexander', ''),
    'buddha': ('Buddha', 'Preaching'),
    'gladiator_helmet': ('Gladiator Helmet', ''),
    'scarab': ('Scarab', 'Monumental Diorite'),
    'idrimi': ('Idrimi', 'King of Alalakh'),
    'nandi_bull': ('Nandi Bull', 'Granite Figure'),
    'septimius_severus': ('Septimius Severus', ''),
    'taweret': ('Taweret', 'Breccia Statue'),
    'asclepius': ('Asclepius', ''),
    'ram_of_amun': ('Ram of Amun', ''),
    'pharaoh_head': ('Pharaoh', '19th Dynasty Head'),
    'lewis_bishop': ('Lewis Bishop', 'Lewis Chessmen'),
    'nereid_lion': ('Nereid Lion', 'Nereid Monument'),
}
SOURCES = {
    'jennings_dog': ('the_jennings_dog', 'The Jennings Dog'),
    'roy_priest': ('a_statue_of_roy_high_priest_of_amun', 'Statue of Roy, High Priest of Amun'),
    'lewis_queen': ('a_queen_from_the_lewis_chessmen', 'Queen from the Lewis Chessmen'),
    'lewis_king': ('a_king_from_the_lewis_chessmen', 'King from the Lewis Chessmen'),
    'zeus': ('colossal_marble_bust_of_zeus', 'Colossal Marble Bust of Zeus'),
    'amenemhat': ('granite_head_of_amenemhat_iii', 'Granite Head of Amenemhat III'),
    'xiuhcoatl': ('stone_figure_of_xiuhcoatl_fire_serpent', 'Stone Figure of Xiuhcoatl, Fire Serpent'),
    'horus_falcon': ('horus_falcon', 'Horus Falcon'),
    'hoa_hakananaia': ('hoa_hakananaia', "Hoa Hakananai'a"),
    'rosetta_stone': ('1e03509704a3490e99a173e53b93e282/scene', 'The Rosetta Stone'),
    'younger_memnon': ('42cc89bb3fd840d7b0356bd536379a92/scene', "Statue of Ramesses II, the 'Younger Memnon'"),
    'antinous': ('62886082c3b144d18ca516b396cf29f5/scene', 'Antinous'),
    'amenhotep': ('53bbed1b8c034cb5ba4f719b5a98e771/scene', 'Seated statue of Amenhotep III'),
    'jericho_skull': ('bdcf4843e0964da2931aa7ab1fc1b99d/scene', 'The Jericho Skull'),
    'sekhmet': ('ec3713c4fc63498d933e6403b0180109/scene', 'Sekhmet'),
    'perikles': ('36ab82f3407e4c31a1373182e6b077ca/scene', 'Bust of Perikles'),
    'marcus_aurelius': ('36fd581851294110a7eda08ec2a20748/scene', 'Marcus Aurelius'),
    'alexander': ('39505bba2c5247eb943b5cde253bf495/scene', 'Alexander'),
    'buddha': ('478175eaaebf413ebf9631783d229b8b/scene', 'Buddha Preaching'),
    'gladiator_helmet': ('71ad17cd1a874c26b84d2ab502628811/scene', 'Gladiator helmet'),
    'scarab': ('d9490735e1124c2e8ef18f32163fdbf5/scene', 'Monumental diorite scarab beetle'),
    'idrimi': ('cc454db8aafc4640926db2948a93176d/scene', 'Statue of Idrimi, king of Alalakh'),
    'nandi_bull': ('d36e6cbac4d04030a62362f23623fd85/scene', 'Granite figure of a Nandi bull'),
    'septimius_severus': ('dac0123f25ab47228321b8abe4129ab1/scene', 'Septimius Severus'),
    'taweret': ('8a74dbb15f5d452e98c6c746983c46f0/scene', 'Breccia statue of Taweret'),
    'asclepius': ('8c7150eddf4a48acab80dcd2fc309193/scene', 'Statue of Asclepius'),
    'ram_of_amun': ('35d49b6d599045d6ba1dd41999b0012e/scene', 'Statue of the ram of Amun'),
    'pharaoh_head': ('245cec225bc140879671735c9d12f095/scene', 'Head of a 19th Dynasty Pharoah'),
    'lewis_bishop': ('6ae2fda4faab4929b92816edd5778e4f/scene', 'A bishop from the Lewis chessmen'),
    'nereid_lion': ('bb41d9410d134d82b11f6366990adc48/scene', 'Nereid monument lion'),
}
ROTATIONS = {
    'rosetta_stone': (0, 90, 0),
    'antinous': (0, -60, 0),
    'jennings_dog': (0, -13, 0),
    'roy_priest': (0, 113, 0),
    'lewis_queen': (0, -86, 0),
    'lewis_king': (0, 0, 4),
    'amenemhat': (0, 100, 0),
    'xiuhcoatl': (0, 51, 0),
    'horus_falcon': (0, 75, 0),
}


def linear(rgb):
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def srgb(rgb):
    return np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)


def bake_color(material, tint, size):
    factor = material.baseColorFactor
    factor = np.ones(3) if factor is None else factor[:3] / 255
    base = material.baseColorTexture
    emission = material.emissiveTexture

    def pixels(image):
        return linear(np.asarray(image.convert('RGB').resize(size, Image.Resampling.LANCZOS)) / 255)

    # Cesar's scan is in emissiveTexture, with black base colour.
    rgb = factor * tint * (1 if base is None else pixels(base))
    if emission is not None:
        rgb = rgb + pixels(emission) * material.emissiveFactor
    rgb = np.broadcast_to(rgb, (size[1], size[0], 3))
    return np.uint8(np.rint(255 * srgb(np.clip(rgb, 0, 1))))


def atlas(materials):
    count = len(materials)
    columns = int(np.ceil(np.sqrt(count)))
    rows = (count + columns - 1) // columns
    pad = 4 if count > 1 else 0
    size = TEXTURE_SIZE
    sheet = Image.new('RGB', (size, size))
    tiles = []
    for i, (material, tint) in enumerate(materials):
        col, row = i % columns, i // columns
        x, y = col * size // columns, row * size // rows
        w = (col + 1) * size // columns - x - 2 * pad
        h = (row + 1) * size // rows - y - 2 * pad
        tile = bake_color(material, tint, (w, h))
        tile = np.pad(tile, ((pad, pad), (pad, pad), (0, 0)), mode='edge')
        sheet.paste(Image.fromarray(tile), (x, y))
        tiles.append((np.array([x + pad, size - y - pad - h]) / size, np.array([w, h]) / size))
    return sheet, tiles


def load_source(path):
    scene = trimesh.load_scene(path, merge_primitives=False, process=False)
    materials, parts = {}, []
    for node in sorted(scene.graph.nodes_geometry):
        world, geom = scene.graph[node]
        mesh = scene.geometry[geom]
        material = mesh.visual.material
        colors = mesh.visual.vertex_attributes.get('color')
        tint = tuple(colors[0, :3]) if colors is not None else (1., 1., 1.)
        if colors is not None and not np.allclose(colors[:, :3], tint):
            raise ValueError(f'{path}: varying vertex colours require a UV bake')
        key = id(material), tint
        materials[key] = material, np.asarray(tint)
        vertices = trimesh.transform_points(mesh.vertices, world)
        faces = mesh.faces if np.linalg.det(world[:3, :3]) > 0 else mesh.faces[:, ::-1]
        # Trimesh converts glTF UVs to bottom-origin UVs when it loads them.
        parts.append((key, vertices, faces, mesh.visual.uv))

    sheet, tiles = atlas(list(materials.values()))
    tile_map = dict(zip(materials, tiles))
    vv, ff, coords, n = [], [], [], 0
    for key, v, f, uv in parts:
        offset, scale = tile_map[key]
        vv.append(v)
        ff.append(f + n)
        coords.append(np.clip(uv, 0, 1) * scale + offset)
        n += len(v)
    return np.vstack(vv), np.vstack(ff), np.vstack(coords), sheet


def simplify(vertices, faces, uv):
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=vertices, face_matrix=faces.astype(np.int32),
                               v_tex_coords_matrix=uv))
    ms.compute_texcoord_transfer_vertex_to_wedge()
    ms.meshing_remove_duplicate_vertices()
    ms.meshing_remove_null_faces()
    ms.meshing_remove_unreferenced_vertices()
    if ms.current_mesh().face_number() > TARGET_FACES:
        ms.meshing_decimation_quadric_edge_collapse_with_texture(
            targetfacenum=TARGET_FACES, preservenormal=True)
    mesh = ms.current_mesh()
    return mesh.vertex_matrix(), mesh.face_matrix(), mesh.wedge_tex_coord_matrix()


def normalize(vertices, angles):
    rotation = trimesh.transformations.euler_matrix(*np.radians(angles))[:3, :3]
    vertices = vertices @ rotation.T
    lo, hi = vertices.min(0), vertices.max(0)
    return (vertices - (lo + hi) / 2) / (hi[1] - lo[1])


def write_obj(path, vertices, faces, wedges):
    normals = trimesh.Trimesh(vertices=vertices, faces=faces, process=False).vertex_normals
    uv, indices = np.unique(wedges.round(7), axis=0, return_inverse=True)
    corners = (np.column_stack((faces.ravel(), indices, faces.ravel())) + 1).reshape(-1, 9)
    with path.open('w', encoding='ascii') as stream:
        np.savetxt(stream, vertices, fmt='v %.7f %.7f %.7f')
        np.savetxt(stream, uv, fmt='vt %.7f %.7f')
        np.savetxt(stream, normals, fmt='vn %.7f %.7f %.7f')
        np.savetxt(stream, corners, fmt='f %d/%d/%d %d/%d/%d %d/%d/%d')


def write_index(output):
    with (output / 'index.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(INDEX_COLUMNS)
        for item, (_, name) in SOURCES.items():
            obj, tex = item + '.obj', item + '.jpg'
            with Image.open(output / tex) as image:
                rgb = np.asarray(image).mean(axis=(0, 1))
            writer.writerow((item, obj, tex, *(f'{x:.6f}' for x in rgb), name,
                             *SHORT_NAMES.get(item, (name, ''))))


def convert(source, output, only=None):
    inputs = {}
    for item, (stem, _) in SOURCES.items():
        if only and item not in only:
            continue
        path, = source.rglob(stem + '.glb')
        inputs[item] = path
    output.mkdir(parents=True, exist_ok=True)
    for item, path in inputs.items():
        v, f, uv, sheet = load_source(path)
        v, f, uv = simplify(v, f, uv)
        v = normalize(v, ROTATIONS.get(item, (0, 0, 0)))
        obj, tex = output / (item + '.obj'), output / (item + '.jpg')
        write_obj(obj, v, f, uv)
        sheet.save(tex, quality=94, subsampling=0)
        print(f'{item}: {len(f):,} triangles', flush=True)
    write_index(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='directory containing the original GLBs (searched recursively)')
    parser.add_argument('--output', type=Path, default=ASSETS)
    parser.add_argument('--only', nargs='+', help='convert just these ids (the index lists all)')
    args = parser.parse_args()
    convert(args.source, args.output, args.only)
