// Mog Off post: nearest-neighbour upscale of the low-res render, 4x4
// ordered (Bayer) dither and colour quantisation, like a PS1 framebuffer.
// uLook: x colour levels per channel (31 = 15-bit), y dither strength (0..1)
uniform vec4 uLook;

out vec4 fragColor;

const float BAYER[16] = float[16](
	0.0, 8.0, 2.0, 10.0,
	12.0, 4.0, 14.0, 6.0,
	3.0, 11.0, 1.0, 9.0,
	15.0, 7.0, 13.0, 5.0);

void main()
{
	vec2 res = uTD2DInfos[0].res.zw;
	ivec2 ip = clamp(ivec2(floor(vUV.st * res)), ivec2(0), ivec2(res) - 1);
	vec4 c = texelFetch(sTD2DInputs[0], ip, 0);
	float levels = max(uLook.x, 1.0);
	float th = (BAYER[(ip.x & 3) + (ip.y & 3) * 4] / 16.0 - 0.5) * uLook.y;
	c.rgb = clamp(floor(c.rgb * levels + th + 0.5) / levels, 0.0, 1.0);
	c.a = 1.0;
	fragColor = TDOutputSwizzle(c);
}
