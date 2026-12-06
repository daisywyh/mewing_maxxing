// Entrance wall banner: the ring apron's red MOG OFF banner and the current
// fighters' names, alternating in a band across the top and scrolling left.
// inputs: 0 apron banner art (6:1), 1 names text (6:1, white on transparent)
// uB: x time (s), y band height (fraction of the wall), z speed (tiles/s),
//     w pixel size (output pixels per banner pixel)
uniform vec4 uB;

out vec4 fragColor;

void main()
{
	vec2 res = uTDOutputInfo.res.zw;
	vec2 q = floor(res / max(uB.w, 1.0));
	vec2 p = (floor(vUV.st * q) + 0.5) / q;
	float y0 = 1.0 - uB.y;
	if (p.y < y0) {
		fragColor = vec4(0.0);
		return;
	}
	float v = (p.y - y0) / uB.y;
	float tileW = 6.0 * uB.y * res.y / res.x;
	float s = p.x / tileW + uB.x * uB.z;
	float f = fract(s);
	vec4 c;
	if (mod(floor(s), 2.0) < 0.5) {
		c = texture(sTD2DInputs[0], vec2(clamp(f, 0.01, 0.99), v));
	} else {
		// red band with the gold trim, from the art's plain left edge
		c = texture(sTD2DInputs[0], vec2(0.03, v));
		vec2 tp = vec2(f, v);
		float sh = texture(sTD2DInputs[1], tp + vec2(-0.006, 0.06)).a;
		for (int i = 0; i < 8; i++) {
			float a = 6.2832 * float(i) / 8.0;
			sh = max(sh, texture(sTD2DInputs[1], tp + vec2(cos(a) * 0.003, sin(a) * 0.018)).a);
		}
		c.rgb = mix(c.rgb, vec3(0.04, 0.06, 0.22), sh);
		c.rgb = mix(c.rgb, vec3(1.0), texture(sTD2DInputs[1], tp).a);
	}
	c.a = 1.0;
	fragColor = TDOutputSwizzle(c);
}
