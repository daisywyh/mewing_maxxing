"""Convert the twelve museum GLBs to textured TouchDesigner OBJ assets."""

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
    'cesar': ('César', 'Louvre'),
    'lewis_queen': ('Lewis Queen', 'Lewis Chessmen'),
    'lewis_king': ('Lewis King', 'Lewis Chessmen'),
    'mass_chalice': ('Mass Chalice', ''),
    'nefertiti': ('Nefertiti', 'Bust'),
    'zeus': ('Zeus', 'Colossal Marble Bust'),
    'amenemhat': ('Amenemhat III', 'Granite Head'),
    'xiuhcoatl': ('Xiuhcoatl', 'Fire Serpent'),
    'horus_falcon': ('Horus Falcon', ''),
    'hoa_hakananaia': ("Hoa Hakananai'a", ''),
}
SOURCES = {
    'jennings_dog': ('the_jennings_dog', 'The Jennings Dog'),
    'roy_priest': ('a_statue_of_roy_high_priest_of_amun', 'Statue of Roy, High Priest of Amun'),
    'cesar': ('cesar_-_louvre_museum', 'César (Louvre)'),
    'lewis_queen': ('a_queen_from_the_lewis_chessmen', 'Queen from the Lewis Chessmen'),
    'lewis_king': ('a_king_from_the_lewis_chessmen', 'King from the Lewis Chessmen'),
    'mass_chalice': ('mass_chalice', 'Mass Chalice'),
    'nefertiti': ('nefertitis_bust_like_in_the_museum', 'Nefertiti Bust'),
    'zeus': ('colossal_marble_bust_of_zeus', 'Colossal Marble Bust of Zeus'),
    'amenemhat': ('granite_head_of_amenemhat_iii', 'Granite Head of Amenemhat III'),
    'xiuhcoatl': ('stone_figure_of_xiuhcoatl_fire_serpent', 'Stone Figure of Xiuhcoatl, Fire Serpent'),
    'horus_falcon': ('horus_falcon', 'Horus Falcon'),
    'hoa_hakananaia': ('hoa_hakananaia', "Hoa Hakananai'a"),
}
ROTATIONS = {
    'jennings_dog': (0, -13, 0),
    'roy_priest': (0, 113, 0),
    'cesar': (0, -95, 0),
    'lewis_queen': (0, -86, 0),
    'lewis_king': (0, 0, 4),
    'nefertiti': (0, 90, 0),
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


def convert(source, output):
    inputs = {}
    for item, (stem, _) in SOURCES.items():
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
    args = parser.parse_args()
    convert(args.source, args.output)
