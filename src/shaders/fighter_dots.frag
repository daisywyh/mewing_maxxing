// Mog Off fighters: obamify dots. One texel per dot.
// in0 swirl map (rg = cutout uv, b = start pitch / 0.05), in1 face target (rgb = end pos)
// uM: x morph 0 object -> 1 mog face, y dot size fade, w time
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
	vec3 p1 = texelFetch(sTD2DInputs[1], ij, 0).rgb * 2.0 - 1.0;
	float h = hash(vec2(ij) + uS.x);
	float h2 = hash(vec2(ij).yx + uS.x * 1.7);

	vec3 p0 = vec3((m.rg - 0.5) * uS.y, 0.0);
	float s0 = m.b * 0.05;

	// staggered start, so the object crumbles into dots instead of all at once
	float k = clamp((uM.x - 0.04 - 0.25 * h) / 0.6, 0.0, 1.0);
	k = k * k * (3.0 - 2.0 * k);
	vec3 p = mix(p0, p1, k);

	// swirl: rotate about the view axis, flare out, lift towards the camera
	float sw = sin(k * 3.14159);
	float ang = sw * (2.2 + 1.2 * h);
	float c = cos(ang), s = sin(ang);
	p.xy = mat2(c, s, -s, c) * p.xy;
	p.xy *= 1.0 + 0.3 * sw * (0.3 + h2);
	p.z += 0.15 * sw * (h2 - 0.2);
	p.y += 0.02 * sw * sin(uM.w * 3.0 + h * 30.0);

	float size = mix(s0, uS.z, k) * (1.0 - 0.3 * sw) * 1.2 * uM.y;
	fragColor = vec4(p, size);
}
