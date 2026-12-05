"""hud plug-in: replace build() with the real implementation.

Contract: see docs/ARCHITECTURE.md. build(comp, ctx) fills the empty COMP
/project1/mogoff/hud; ctx is the dict made in mogoff.build.make_ctx.
"""
from .placeholders import build_hud as _placeholder


def build(comp, ctx):
    _placeholder(comp, ctx)
