// Packs the four cube sides left to right into one strip (side 1 first).
out vec4 fragColor;

void main()
{
	float x = vUV.s * 4.0;
	vec2 uv = vec2(fract(x), vUV.t);
	vec4 c;
	if (x < 1.0)
		c = texture(sTD2DInputs[0], uv);
	else if (x < 2.0)
		c = texture(sTD2DInputs[1], uv);
	else if (x < 3.0)
		c = texture(sTD2DInputs[2], uv);
	else
		c = texture(sTD2DInputs[3], uv);
	fragColor = TDOutputSwizzle(c);
}
