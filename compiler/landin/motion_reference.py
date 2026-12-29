"""Take three snapshots with the reference driver's normal IR projection."""
import os
import subprocess

from local_reference import DISPATCH, HERE, insert


def build(output, reference):
    output.mkdir()
    project = output / "motion.gpr"
    project.write_text(f'''project Motion extends "{HERE / 'reference.gpr'}" is
   for Source_Dirs use (".");
   for Object_Dir use "obj";
end Motion;
''')
    source = (HERE / "reference.adb").read_text()
    source = source.replace("65_457", "65_427").replace("65_458", "65_428")
    # Keep one copy of the dump. A pass can change instruction and
    # block numbering, so each projection includes all the origins.
    start = source.index("         for J in 1 .. U.Item_Count loop",
                         source.index("            Analysis;\n            return;"))
    stop = source.index("      end Lowered_Code;", start)
    dump = source[start:stop]
    # Split long continuations after nesting the projection one level.
    for token in ("I.Part_Position (K -", "| I.Indirect_Call =>",
                  "(U.Variant_Payload_Field_Of", "U.Assembly_Operand_Count (Id, V) loop",
                  "(U.Measured_Of (Id, V)"):
        dump = dump.replace(" " + token, "\n                                " + token)
    source = source[:start] + "         Projection;\n" + source[stop:]
    source = insert(source, "      begin\n         Lower.Run", """
         procedure Projection;
         procedure Projection is
         begin
""" + "".join("   " + s if s.strip() else s for s in dump.splitlines(True)) + """
         end Projection;

         procedure Snapshot (Tag : Natural);
         procedure Snapshot (Tag : Natural) is
         begin
            I.Verifier.Verify_Pass (U, P.Target (Work));
            Number (Tag);
            Put (ASCII.LF);
            for J in 1 .. U.Item_Count loop
               declare
                  Id : constant I.Item_Id := I.Item_Id (J);
               begin
                  for K in 1 .. U.Value_Count (Id) loop
                     declare
                        V : constant I.Value_Id := I.Value_Id (K);
                        E : constant I.Effects.Effect_Set :=
                          I.Effects.Of_Code (U.Op_Of (Id, V));
                     begin
                        Number (20);
                        Number (Boolean'Pos (E.Reads)
                          + 2 * Boolean'Pos (E.Writes)
                          + 4 * Boolean'Pos (E.Calls)
                          + 8 * Boolean'Pos (E.Traps)
                          + 16 * Boolean'Pos (E.Control)
                          + 32 * Boolean'Pos (E.Adjacency));
                        Number (Boolean'Pos (U.Is_Within_Width (Id, V)));
                        Put (ASCII.LF);
                     end;
                  end loop;
               end;
            end loop;
            Origins;
            Projection;
         end Snapshot;
""")
    start = "         if Header <= 65_470 then"
    dispatch = DISPATCH.replace("65_456", "65_436").replace(
        "I.Local_Reference", "I.Simplification").replace("               Origins;", """
               I.If_Conversion.Run_On_Verified (U, P.Target (Work), Objective);
               Snapshot (21);
               I.Hoisting.Run_On_Verified (U, P.Target (Work), Objective);
               Snapshot (22);
               I.Layout.Run_On_Verified (U, P.Target (Work), Objective);
               Snapshot (23);
               return;""")
    if source.count(start) != 1:
        raise ValueError("missing motion comparison dispatch")
    (output / "reference.adb").write_text("""with Landin.IR.If_Conversion;
with Landin.IR.Hoisting;
with Landin.IR.Simplification;
""" + source.replace(start, dispatch))
    subprocess.run(["gprbuild", "-p", "-P", project], check=True,
                   env=dict(os.environ, REFERENCE_OUTPUT=str(reference.parent)))
    return output / "obj/reference"
