// Mog Off film frame (1920x1080).
// Inputs: 0 film scene (after the PS1 post), 1 HUD (square, premultiplied),
// 2..5 cube sides 1..4.
// uFilm: x multiview mix (the cube unfolded as a strip), y fade to black,
//        z HUD alpha
uniform vec4 uFilm;

out vec4 fragColor;

void main()
{
	vec2 uv = vUV.st;
	float aspect = uTDOutputInfo.res.z / uTDOutputInfo.res.w;
	vec3 c = texture(sTD2DInputs[0], uv).rgb;

	// HUD: the cube face's square scoreboard, centred at full height.
	vec2 h = vec2((uv.x - 0.5) * aspect + 0.5, uv.y);
	if (h.x >= 0.0 && h.x <= 1.0) {
		vec4 hud = texture(sTD2DInputs[1], h) * uFilm.z;
		c = hud.rgb + c * (1.0 - hud.a);
	}

	// Multiview: the four cube faces side by side as a letterboxed strip.
	if (uFilm.x > 0.0) {
		float sh = aspect / 4.0;                  // strip height in uv
		vec2 s = vec2(uv.x * 4.0, (uv.y - 0.5) / sh + 0.5);
		vec3 m = vec3(0.0);
		if (s.y >= 0.0 && s.y <= 1.0) {
			vec2 f = vec2(fract(s.x), s.y);
			int k = int(clamp(floor(s.x), 0.0, 3.0));
			if (k == 0) m = texture(sTD2DInputs[2], f).rgb;
			else if (k == 1) m = texture(sTD2DInputs[3], f).rgb;
			else if (k == 2) m = texture(sTD2DInputs[4], f).rgb;
			else m = texture(sTD2DInputs[5], f).rgb;
		}
		c = mix(c, m, step(0.5, uFilm.x));
	}

	c *= 1.0 - clamp(uFilm.y, 0.0, 1.0);
	fragColor = TDOutputSwizzle(vec4(c, 1.0));
}
