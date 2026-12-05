// Mog Off fighters: skin of one head.
// in0 catalogue cutout, in1 mewing face photo (face_crop.png)
// uM: x morph 0 item -> 1 mewing face, y grotesque; uC: item mean colour
uniform vec4 uM;
uniform vec4 uC;
out vec4 fragColor;

void main()
{
	vec2 uv = vUV.st;
	vec2 iu = (uv - 0.5) * vec2(1.0, 1.509) * 1.05 + 0.5;
	vec4 it = texture(sTD2DInputs[0], iu);
	if (any(lessThan(iu, vec2(0.0))) || any(greaterThan(iu, vec2(1.0))))
		it = vec4(0.0);
	vec3 item = it.rgb + uC.rgb * (1.0 - it.a);

	vec3 face = texture(sTD2DInputs[1], uv).rgb;
	float lum = dot(face, vec3(0.3, 0.59, 0.11));
	// face keeps its own shading; the item's colours and pattern soak in
	float lc = max(dot(uC.rgb, vec3(0.3, 0.59, 0.11)), 0.05);
	vec3 tinted = face * mix(vec3(1.0), clamp(uC.rgb / lc, 0.0, 2.0), 0.3);
	vec3 soaked = mix(tinted, it.rgb / max(it.a, 0.01) * (0.3 + 1.4 * lum), 0.08 * it.a);
	float k = smoothstep(0.15, 0.85, uM.x);
	vec3 c = mix(item, soaked, k);

	float gr = uM.y;
	c = mix(c, pow(c, vec3(1.25)) * 1.1, gr * 0.6);           // harsher contrast
	float l = dot(c, vec3(0.3, 0.59, 0.11));
	c = mix(vec3(l), c, 1.0 + 0.35 * gr);                     // oversaturate
	fragColor = TDOutputSwizzle(vec4(c, 1.0));
}
