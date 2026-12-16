"""Procedural PBR materials with editable shader graphs."""
import math
import bpy

def ceramic(name, dark=(.015,.08,.12), light=(.06,.42,.48), scale=5.0,
            roughness=.28, bump=.12):
    if (not math.isfinite(scale) or scale<=0 or not 0<=roughness<=1
            or not 0<=bump<=1 or any(not 0<=v<=1 for v in (*dark,*light))
            or len(dark)!=3 or len(light)!=3):
        raise ValueError("Invalid material parameters")
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    links=mat.node_tree.links
    shader=nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value=roughness
    shader.inputs["Coat Weight"].default_value=.24
    shader.inputs["Coat Roughness"].default_value=.18
    tex=nodes.new("ShaderNodeTexCoord")
    tex.location=(-780,100)
    noise=nodes.new("ShaderNodeTexNoise")
    noise.location=(-560,150)
    noise.inputs["Scale"].default_value=scale
    noise.inputs["Detail"].default_value=4
    links.new(tex.outputs["Generated"],noise.inputs["Vector"])
    ramp=nodes.new("ShaderNodeValToRGB")
    ramp.location=(-300,200)
    ramp.color_ramp.elements[0].position=.22
    ramp.color_ramp.elements[0].color=(*dark,1)
    ramp.color_ramp.elements[1].position=.8
    ramp.color_ramp.elements[1].color=(*light,1)
    links.new(noise.outputs["Fac"],ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"],shader.inputs["Base Color"])
    fine=nodes.new("ShaderNodeTexNoise")
    fine.location=(-560,-220)
    fine.inputs["Scale"].default_value=scale*18
    fine.inputs["Detail"].default_value=2
    links.new(tex.outputs["Generated"],fine.inputs["Vector"])
    normal=nodes.new("ShaderNodeBump")
    normal.location=(-290,-160)
    normal.inputs["Strength"].default_value=bump
    normal.inputs["Distance"].default_value=.035
    links.new(fine.outputs["Fac"],normal.inputs["Height"])
    links.new(normal.outputs["Normal"],shader.inputs["Normal"])
    return mat

def inspect_material(mat):
    if not mat.use_nodes or mat.node_tree is None:
        return dict(valid=False)
    nodes=mat.node_tree.nodes
    outputs=[n for n in nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output]
    if not outputs or not outputs[0].inputs["Surface"].is_linked:
        return dict(valid=False)
    # Traverse actual upstream links, rather than counting disconnected nodes.
    todo=[outputs[0]]
    seen=set()
    while todo:
        node=todo.pop()
        if node in seen:
            continue
        seen.add(node)
        todo.extend(link.from_node for socket in node.inputs for link in socket.links)
    shaders=[n for n in seen if n.type=="BSDF_PRINCIPLED"]
    return dict(valid=bool(shaders),connected_nodes=len(seen),
                procedural_color=any(n.inputs["Base Color"].is_linked for n in shaders),
                normal_detail=any(n.inputs["Normal"].is_linked for n in shaders))
