// Mog Off fighters: obamify dots. One texel per dot.
// in0 swirl map (rgb = start pos on the museum item * 0.5 + 0.5, a = start pitch / 0.05)
// in1 face target, in2 mog target (rgb = end pos * 0.5 + 0.5, a = end size / 0.05)
// uM: x morph 0 3D object -> 1 mog face, y grotesque, z implode, w time
// uS: x seed, y card size, z end pitch
// uV: x voxel stride (one voxel per stride x stride texels), y voxel grid pitch
// out rgb = position (head space), a = dot size
uniform vec4 uM;
uniform vec4 uS;
uniform vec4 uV;
out vec4 fragColor;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

void main()
{
	ivec2 ij = ivec2(gl_FragCoord.xy);
	vec4 m = texelFetch(sTD2DInputs[0], ij, 0);
	vec4 tf = texelFetch(sTD2DInputs[1], ij, 0);
	vec3 pf = tf.rgb * 2.0 - 1.0;
	vec3 pm = texelFetch(sTD2DInputs[2], ij, 0).rgb * 2.0 - 1.0;
	float h = hash(vec2(ij) + uS.x);
	float h2 = hash(vec2(ij).yx + uS.x * 1.7);
	float h3 = hash(vec2(ij) * 0.37 + uS.x * 3.1);

	// start: a point on the item's surface (item scaled by the card size)
	vec3 p0 = (m.rgb * 2.0 - 1.0) * uS.y;
	float s0 = m.a * 0.05 * uS.y * 1.3;

	vec3 p1 = mix(pf, pm, uM.y);
	p1.z += 0.008 * uM.y * sin(uM.w * 9.0 + h * 40.0);

	// staggered flights (top of the face lands first), so at any moment some voxels
	// are still on the object, some swirling and some already on the face
	float delay = 0.35 * clamp(0.5 - p1.y, 0.0, 1.0) + 0.12 * h;
	float k = clamp((uM.x - 0.04 - delay) / 0.38, 0.0, 1.0);
	k = k * k * (3.0 - 2.0 * k);
	vec3 p = mix(p0, p1, k);
	float arc = sin(k * 3.14159);

	// break apart: burst outward and up off the object, then condense
	p.xz *= 1.0 + 0.9 * arc * (0.6 + 0.8 * h2);
	p.y += arc * (0.08 + 0.18 * h3);
	// swirl: each voxel orbits the vertical axis on its own radius and turns,
	// unwinding to zero as it lands (radii follow the object -> face shape,
	// so it reads as a vortex column, never a ball)
	float th = 6.2832 * (1.0 - k) * (1.0 - k) * (h2 < 0.5 ? 1.0 : 0.75) * (k > 0.0 ? 1.0 : 0.0);
	p.xz = mat2(cos(th), -sin(th), sin(th), cos(th)) * p.xz;

	float size = mix(s0, tf.a * 0.05 * 1.25, k) * (1.0 - 0.7 * arc);

	float im = uM.z;
	if (im > 0.0) {
		vec3 r = vec3(h, h2, h3) - 0.5;
		p = mix(p + r * 0.4 * sin(im * 3.14159), r * 0.04, smoothstep(0.3, 1.0, im));
		size *= 1.0 - 0.6 * im;
	}
	// chunky PS1 voxels that read on an LED wall: keep one dot in stride^2,
	// snap it to a 3D grid and size it to the grid pitch
	int st = max(int(uV.x), 1);
	if (ij.x % st != 0 || ij.y % st != 0) size = 0.0;
	else if (uV.y > 0.0) {
		size = uV.y * 0.98 * (size > 0.0 ? 1.0 : 0.0) * (1.0 - 0.6 * im);
		p = floor(p / uV.y + 0.5) * uV.y;
	}
	fragColor = vec4(p, size);
}
