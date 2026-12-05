// Mog Off fighters: obamify dots. One texel per dot.
// in0 swirl map (rg = cutout uv, b = depth / 0.3, a = start pitch / 0.05)
// in1 face target, in2 mog target (rgb = end pos * 0.5 + 0.5)
// uM: x morph 0 3D object -> 1 mog face, y grotesque, z implode, w time
// uS: x seed, y card size, z end pitch
// out rgb = position (head space), a = dot size
uniform vec4 uM;
uniform vec4 uS;
out vec4 fragColor;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

void main()
{
	ivec2 ij = ivec2(gl_FragCoord.xy);
	vec4 m = texelFetch(sTD2DInputs[0], ij, 0);
	vec3 pf = texelFetch(sTD2DInputs[1], ij, 0).rgb * 2.0 - 1.0;
	vec3 pm = texelFetch(sTD2DInputs[2], ij, 0).rgb * 2.0 - 1.0;
	float h = hash(vec2(ij) + uS.x);
	float h2 = hash(vec2(ij).yx + uS.x * 1.7);
	float h3 = hash(vec2(ij) * 0.37 + uS.x * 3.1);

	// start: a puffed-up 3D object, dots split between its front and back skin
	float side = h3 < 0.55 ? 1.0 : -1.0;
	vec3 p0 = vec3((m.rg - 0.5) * uS.y, side * m.b * 0.3);
	float s0 = m.a * 0.05 * 1.5;

	vec3 p1 = mix(pf, pm, uM.y);
	p1.z += 0.008 * uM.y * sin(uM.w * 9.0 + h * 40.0);

	float k = clamp((uM.x - 0.04 - 0.25 * h) / 0.6, 0.0, 1.0);
	k = k * k * (3.0 - 2.0 * k);
	vec3 p = mix(p0, p1, k);

	float sw = sin(k * 3.14159);
	float ang = sw * (2.2 + 1.2 * h);
	float c = cos(ang), s = sin(ang);
	p.xy = mat2(c, s, -s, c) * p.xy;
	p.xy *= 1.0 + 0.3 * sw * (0.3 + h2);
	p.z += 0.15 * sw * (h2 - 0.2);

	float size = mix(s0, uS.z * 1.25, k) * (1.0 - 0.3 * sw);

	float im = uM.z;
	if (im > 0.0) {
		vec3 r = vec3(h, h2, h3) - 0.5;
		p = mix(p + r * 0.4 * sin(im * 3.14159), r * 0.04, smoothstep(0.3, 1.0, im));
		size *= 1.0 - 0.6 * im;
	}
	fragColor = vec4(p, size);
}
