// Mog Off PS1 material: pixel stage. Flat (per-face) shading from screen
// derivatives, nearest-neighbour textures, distance fog and a banded sky.
// The constants below are the global look of the arena; edit them live.
uniform vec4 uDiffuse;
uniform vec4 uMode;
uniform sampler2D sTex;

const vec3 KEY_DIR   = vec3(-0.35, -1.0, -0.45);   // direction the key light travels
const vec3 KEY_COL   = vec3(1.05, 0.92, 0.78);
const vec3 RIM1_DIR  = vec3(0.9, -0.15, 0.6);
const vec3 RIM1_COL  = vec3(0.85, 0.10, 0.65);      // magenta rim
const vec3 RIM2_DIR  = vec3(-0.8, -0.1, -0.7);
const vec3 RIM2_COL  = vec3(0.05, 0.55, 0.95);      // cyan rim
const vec3 AMBIENT   = vec3(0.20, 0.17, 0.26);
const vec3 FOG_COL   = vec3(0.09, 0.03, 0.12);
const float FOG_NEAR = 9.0;
const float FOG_FAR  = 45.0;

const vec3 SKY_GROUND  = vec3(0.04, 0.02, 0.06);
const vec3 SKY_HORIZON = vec3(1.00, 0.45, 0.12);
const vec3 SKY_MID     = vec3(0.75, 0.12, 0.42);
const vec3 SKY_TOP     = vec3(0.07, 0.03, 0.22);
const float SKY_BANDS  = 14.0;

in Vertex {
	vec4 color;
	vec3 worldPos;
	vec2 texCoord0;
	noperspective vec2 affineUV;
	float camDist;
	flat vec3 camPos;
} iVert;

layout(location = 0) out vec4 fragColor;

vec4 fetchNearest(sampler2D s, vec2 uv)
{
	ivec2 sz = textureSize(s, 0);
	vec2 f = fract(uv);
	ivec2 p = clamp(ivec2(f * vec2(sz)), ivec2(0), sz - 1);
	return texelFetch(s, p, 0);
}

const vec3 SUN_DIR = normalize(vec3(-0.6, 0.12, -0.8));

// Tekken 2 style sunset: banded gradient, low sun, streaky clouds.
vec3 sky(vec3 dir)
{
	float h = floor(clamp(dir.y, -1.0, 1.0) * SKY_BANDS) / SKY_BANDS;
	if (h < 0.0)
		return mix(SKY_HORIZON * 0.35, SKY_GROUND, clamp(-h * 4.0, 0.0, 1.0));
	vec3 c = mix(SKY_HORIZON, SKY_MID, smoothstep(0.0, 0.3, h));
	c = mix(c, SKY_TOP, smoothstep(0.25, 0.8, h));
	float az = atan(dir.z, dir.x);
	float hy = dir.y;
	float streak = sin(az * 23.0 + sin(az * 5.0) * 3.0 + hy * 40.0) * 0.5 + 0.5;
	float band = smoothstep(0.04, 0.08, hy) * (1.0 - smoothstep(0.14, 0.2, hy));
	float cloud = step(0.7, streak) * step(0.5, band);
	c = mix(c, vec3(0.98, 0.62, 0.48), cloud * 0.55);
	float sun = dot(dir, SUN_DIR);
	c += vec3(1.0, 0.6, 0.2) * pow(max(sun, 0.0), 24.0) * 0.8;
	c = mix(c, vec3(1.0, 0.95, 0.75), step(0.9985, sun));
	return c;
}

void main()
{
	TDCheckDiscard();
	vec4 c = uDiffuse * iVert.color;
	if (uMode.x > 1.5)
		c *= fetchNearest(sTex, iVert.affineUV);
	else if (uMode.x > 0.5)
		c *= fetchNearest(sTex, iVert.texCoord0);

	vec3 camPos = iVert.camPos;

	if (uMode.z > 0.5) {
		c.rgb *= sky(normalize(iVert.worldPos - camPos));
	} else if (uMode.y < 0.5) {
		vec3 n = normalize(cross(dFdx(iVert.worldPos), dFdy(iVert.worldPos)));
		if (dot(n, camPos - iVert.worldPos) < 0.0)
			n = -n;
		vec3 light = AMBIENT;
		light += KEY_COL * max(dot(n, -normalize(KEY_DIR)), 0.0);
		light += RIM1_COL * max(dot(n, -normalize(RIM1_DIR)), 0.0) * 0.6;
		light += RIM2_COL * max(dot(n, -normalize(RIM2_DIR)), 0.0) * 0.6;
		c.rgb *= light;
		float fog = smoothstep(FOG_NEAR, FOG_FAR, iVert.camDist);
		c.rgb = mix(c.rgb, FOG_COL, fog);
	}

	TDAlphaTest(c.a);
	fragColor = TDOutputSwizzle(c);
}
