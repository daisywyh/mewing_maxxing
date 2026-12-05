// Mog Off fighters: position of every point of one head.
// in0 morph map (rg = cutout uv), in1 face target (rgb = end pos, a = grotesque push)
// uM: x morph 0 item card -> 1 mewing face, y grotesque, z implode, w time
// uS: x seed, y card size
uniform vec4 uM;
uniform vec4 uS;
out vec4 fragColor;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

void main()
{
	ivec2 ij = ivec2(gl_FragCoord.xy);
	vec4 m = texelFetch(sTD2DInputs[0], ij, 0);
	vec4 t = texelFetch(sTD2DInputs[1], ij, 0);
	float h = hash(vec2(ij) + uS.x);
	float h2 = hash(vec2(ij).yx + uS.x * 1.7);

	vec2 suv = m.rg - 0.5;
	vec3 p0 = vec3(suv * uS.y, 0.04 * cos(suv.x * 3.1416) + 0.02 * (h - 0.5));

	vec3 p1 = t.rgb * 2.0 - 1.0;
	float g = (t.a * 2.0 - 1.0) * uM.y;
	vec3 n = normalize(vec3(p1.x * 1.6, p1.y * 0.5, 0.4));
	p1 += n * g * 0.14;
	p1.x *= 1.0 + 0.25 * uM.y * smoothstep(0.1, -0.4, p1.y);   // jaw widens
	p1.z += 0.006 * uM.y * sin(uM.w * 9.0 + h * 40.0);         // twitch

	float k = clamp(uM.x * 1.6 - h * 0.6, 0.0, 1.0);
	k = k * k * (3.0 - 2.0 * k);
	vec3 p = mix(p0, p1, k);
	float arc = sin(k * 3.14159);
	p += vec3((h - 0.5) * 0.5, (h2 - 0.5) * 0.3, 0.2 + 0.2 * h2) * arc;

	float im = uM.z;
	if (im > 0.0) {
		vec3 r = vec3(h, h2, hash(vec2(h, h2))) - 0.5;
		vec3 crumple = p + r * 0.35 * sin(im * 3.14159) + vec3(0.0, 0.0, -0.1) * im;
		p = mix(crumple, r * 0.06, smoothstep(0.35, 1.0, im));
	}
	fragColor = vec4(p, 1.0);
}
