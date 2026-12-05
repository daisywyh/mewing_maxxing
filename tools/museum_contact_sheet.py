"""Render a contact sheet from the generated OBJ and JPEG files with EGL."""

import argparse
import csv
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import trimesh

from convert_museum import ASSETS, INDEX_COLUMNS, ROOT, SOURCES, TARGET_FACES, TEXTURE_SIZE


class Renderer:
    def __init__(self, size):
        self.size = size
        self.ctx = ctx = moderngl.create_standalone_context(backend='egl')
        ctx.enable(moderngl.DEPTH_TEST)
        self.target = ctx.simple_framebuffer((size * 2, size * 2))
        self.program = ctx.program(
            vertex_shader="""
                #version 330
                in vec3 position;
                in vec3 normal;
                in vec2 uv;
                out vec3 n;
                out vec2 st;
                void main() {
                    gl_Position = vec4(position.xy, -position.z, 1);
                    n = normal;
                    st = uv;
                }
            """,
            fragment_shader="""
                #version 330
                uniform sampler2D albedo;
                in vec3 n;
                in vec2 st;
                out vec4 frag;
                void main() {
                    vec3 key = normalize(vec3(-0.48, 0.72, 1));
                    vec3 fill = normalize(vec3(0.7, 0.1, 1));
                    vec3 N = normalize(n);
                    float light = 0.64 + 0.30 * max(dot(N, key), 0.0)
                                       + 0.10 * max(dot(N, fill), 0.0);
                    frag = vec4(texture(albedo, st).rgb * light, 1);
                }
            """,
        )

    def render(self, mesh, tex, angles=(0, 0, 0)):
        rotation = trimesh.transformations.euler_matrix(*np.radians(angles))[:3, :3]
        v = mesh.vertices @ rotation.T
        v *= 1.75 / np.ptp(v, axis=0)[:2].max()
        v[:, 2] *= 0.9 / max(0.9, np.abs(v[:, 2]).max())
        data = np.column_stack((v, mesh.vertex_normals @ rotation.T, mesh.visual.uv))
        ctx = self.ctx
        vbo = ctx.buffer(data.astype('f4').tobytes())
        ibo = ctx.buffer(mesh.faces.astype('i4').tobytes())
        vao = ctx.vertex_array(self.program, [(vbo, '3f 3f 2f', 'position', 'normal', 'uv')], ibo)
        # The JPEG stays top-down on disk; OpenGL uploads its bottom row first.
        texture = ctx.texture(tex.size, 3, tex.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes())
        texture.repeat_x = texture.repeat_y = False
        texture.build_mipmaps()
        texture.use()
        self.target.use()
        self.target.clear(0.11, 0.13, 0.17)
        vao.render()
        img = Image.frombytes('RGB', self.target.size, self.target.read(components=3))
        for resource in (vao, ibo, vbo, texture):
            resource.release()
        return img.transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize((self.size, self.size), Image.Resampling.LANCZOS)


def load_assets(path):
    with (path / 'index.csv').open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    if reader.fieldnames != list(INDEX_COLUMNS) or [r['id'] for r in rows] != list(SOURCES):
        raise ValueError(f'Museum index must list the twelve items with {",".join(INDEX_COLUMNS)}')
    for row in rows:
        item = row['id']
        if row['name'] != SOURCES[item][1]:
            raise ValueError(f'{item}: display name does not match the source table')
        if (row['obj'], row['tex']) != (item + '.obj', item + '.jpg'):
            raise ValueError(f'{item}: invalid asset filenames')
        mesh = trimesh.load_mesh(path / row['obj'], process=False, skip_materials=True)
        with Image.open(path / row['tex']) as image:
            if image.format != 'JPEG' or image.mode != 'RGB' or image.size != (TEXTURE_SIZE,) * 2:
                raise ValueError(f'{item}: expected a {TEXTURE_SIZE} px RGB JPEG')
            tex = image.copy()
        rgb = np.asarray(tex).mean(axis=(0, 1))
        if not np.allclose(rgb, [float(row[k]) for k in 'rgb'], atol=5e-7, rtol=0):
            raise ValueError(f'{item}: mean colour does not match JPEG')
        if mesh.faces.shape[1] != 3 or not 0 < len(mesh.faces) <= TARGET_FACES:
            raise ValueError(f'{item}: unexpected triangle count')
        if not np.allclose(mesh.bounds.mean(0), 0, atol=1e-6) or not np.isclose(mesh.extents[1], 1):
            raise ValueError(f'{item}: expected a centred mesh with height 1')
        if len(mesh.visual.uv) != len(mesh.vertices) or not np.isfinite(mesh.visual.uv).all():
            raise ValueError(f'{item}: incomplete UVs')
        yield row['name'], mesh, tex


def contact_sheet(path, output):
    size, label, gap, cols = 300, 32, 12, 4
    rows = (len(SOURCES) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (size + gap) + gap, rows * (size + label + gap) + gap), '#11141b')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(ROOT / 'assets/ring/fonts/RussoOne-Regular.ttf', 14)
    renderer = Renderer(size)
    for i, (name, mesh, tex) in enumerate(load_assets(path)):
        x = gap + i % cols * (size + gap)
        y = gap + i // cols * (size + label + gap)
        sheet.paste(renderer.render(mesh, tex), (x, y))
        draw.text((x + size / 2, y + size + label / 2), name, font=font, anchor='mm', fill='#f0edf6')
        print(f'{name}: rendered {len(mesh.faces):,} triangles from OBJ + JPEG')
    sheet.save(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, default=ASSETS)
    parser.add_argument('--output', type=Path, default=ROOT / 'docs/museum_contact_sheet.png')
    args = parser.parse_args()
    contact_sheet(args.assets, args.output)
