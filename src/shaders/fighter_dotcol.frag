// Mog Off fighters: dot colour = its catalogue cutout pixel.
// in0 swirl map (rg = cutout uv), in1 cutout
out vec4 fragColor;

void main()
{
	vec4 m = texelFetch(sTD2DInputs[0], ivec2(gl_FragCoord.xy), 0);
	vec4 c = texture(sTD2DInputs[1], m.rg);
	fragColor = vec4(c.a > 0.01 ? c.rgb / c.a : c.rgb, 1.0);
}
