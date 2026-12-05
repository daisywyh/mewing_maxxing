// Mog Off fighters: colour of every point = its catalogue cutout pixel.
// in0 morph map (rg = cutout uv), in1 cutout. uM.y grotesque darkens a little.
uniform vec4 uM;
out vec4 fragColor;

void main()
{
	vec4 m = texelFetch(sTD2DInputs[0], ivec2(gl_FragCoord.xy), 0);
	vec4 c = texture(sTD2DInputs[1], m.rg);
	vec3 col = c.a > 0.01 ? c.rgb / c.a : c.rgb;
	col = mix(col, col * col * 1.4, 0.4 * uM.y);
	fragColor = vec4(col, 1.0);
}
