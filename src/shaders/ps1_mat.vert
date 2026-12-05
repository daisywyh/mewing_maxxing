// Mog Off PS1 material: vertex stage.
// uMode: x texture (0 off, 1 perspective, 2 affine/PS1 warp), y unlit,
//        z sky gradient, w vertex snap grid in pixels (0 = off)
uniform vec4 uMode;
uniform vec4 uWobble;   // x time (s), y jitter in render pixels, z steps per second

float hash13(vec3 p)
{
	p = fract(p * 0.1031);
	p += dot(p, p.zyx + 31.32);
	return fract((p.x + p.y) * p.z);
}

out Vertex {
	vec4 color;
	vec3 worldPos;
	vec2 texCoord0;
	noperspective vec2 affineUV;
	float camDist;
	flat vec3 camPos;
} oVert;

void main()
{
	vec4 worldPos = TDDeform(P);
	vec4 clip = TDWorldToProj(worldPos);
	if (uMode.w > 0.0 && clip.w > 0.0) {
		float g = uMode.w * 0.5;
		vec2 ndc = clip.xy / clip.w;
		// PS1 wobble: each vertex jitters a fraction of a pixel a few times a
		// second, so affine textures shimmer even under a fixed camera.
		float step_t = floor(uWobble.x * uWobble.z);
		vec3 key = floor(worldPos.xyz * 37.0) + vec3(step_t);
		vec2 jit = vec2(hash13(key), hash13(key + 17.0)) - 0.5;
		ndc = floor(ndc * g + 0.5 + jit * uWobble.y) / g;
		clip.xy = ndc * clip.w;
	}
	gl_Position = clip;

	oVert.worldPos = worldPos.xyz;
	oVert.color = TDInstanceColor(TDPointColor());
	vec3 t = TDInstanceTexCoord(uv[0]);
	oVert.texCoord0 = t.st;
	oVert.affineUV = t.st;
	vec3 camPos = uTDMats[TDCameraIndex()].camInverse[3].xyz;
	oVert.camDist = length(worldPos.xyz - camPos);
	oVert.camPos = camPos;
}
