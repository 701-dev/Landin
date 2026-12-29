"""Build an observation point before Simplify's proof walk, for tests only.

Keep the production package and driver untouched. The extended project
shadows just the comparison driver and compiles a private copy of the
current simplifier under a distinct unit name. Fail on moved seams.
"""
from pathlib import Path
import os
import subprocess

HERE = Path(__file__).resolve().parent
ADA = HERE.parent / "ada/src/checking"


def insert(source, before, code):
    if source.count(before) != 1:
        raise ValueError(f"expected one Ada observation point at {before!r}")
    return source.replace(before, code + before)


TRACE = """         if Observe then
            Report (17);
            Report (Natural (Item));
            Report (Required (Positive (Item)));
            Report (Boolean'Pos (Revisit (Positive (Item))));
            New_Line;
            for S in Eligible'Range loop
               Report (18);
               Report (S);
               Report (Boolean'Pos (Eligible (S)));
               Report (Boolean'Pos (Watched (S)));
               Report (Store_Total (S));
               New_Line;
            end loop;
            for V in Alias'Range loop
               Report (19);
               Report (V);
               Report (Natural (Alias (V)));
               Report (Natural (Class (V)));
               Report (Boolean'Pos (Required_Proof (V)));
               Report (Boolean'Pos (Keep (Held.Values.First + V)));
               Report (Opcode'Pos (Code_At (Value_Id (V)).Op));
               for A in 1 .. Code_At (Value_Id (V)).Args loop
                  Report (Natural (Operand (Code_At (Value_Id (V)), A)));
               end loop;
               New_Line;
            end loop;
            return;
         end if;
"""

DISPATCH = """         if Header <= 65_456 then
            declare
               Profile : constant Natural := (65_456 - Header) / 2;
               Objective : constant Landin.Optimization.Objective :=
                 Landin.Optimization.Objective'Val (Natural'Min (Profile, 2));
            begin
               if Profile = 4 then
                  Inline_Calls (2);
               end if;
               I.Verifier.Verify_Pass (U, P.Target (Work));
               I.Vector_Slots.Run_On_Verified (U, P.Target (Work), Objective);
               I.Verifier.Verify_Pass (U, P.Target (Work));
               I.Local_Reference.Run_On_Verified
                 (U, P.Target (Work), Objective, Profile = 3);
               I.Verifier.Verify_Pass (U, P.Target (Work));
               Origins;
            end;
         elsif Header <= 65_470 then"""


def build(output, reference):
    output.mkdir()
    project = output / "local.gpr"
    project.write_text(f'''project Local extends "{HERE / 'reference.gpr'}" is
   for Source_Dirs use (".");
   for Object_Dir use "obj";
end Local;
''')
    for ext in ("ads", "adb"):
        name = f"landin-ir-simplification.{ext}"
        source = (ADA / name).read_text().replace("Landin.IR.Simplification",
                                                 "Landin.IR.Local_Reference")
        if ext == "adb":
            source = "with Interfaces.C;\n" + source
            source = insert(source, "   package Flags is new", """   function Observe return Boolean is (True);
   function Putchar (Byte : Interfaces.C.int) return Interfaces.C.int
     with Import, Convention => C, External_Name => "putchar";

   procedure Report (N : Natural);
   procedure Report (N : Natural) is
      use type Interfaces.C.int;
   begin
      for Ch of Natural'Image (N) loop
         if Putchar (Character'Pos (Ch)) < 0 then
            raise Program_Error;
         end if;
      end loop;
   end Report;

   procedure New_Line;
   procedure New_Line is
      use type Interfaces.C.int;
   begin
      if Putchar (10) < 0 then
         raise Program_Error;
      end if;
   end New_Line;

""")
            source = insert(source, "         --  D211 removes a check", TRACE)
            source = insert(source, "      if (for some Again of Revisit", """      if Observe then
         return;
      end if;
""")
        (output / f"landin-ir-local_reference.{ext}").write_text(source)
    main = (HERE / "reference.adb").read_text()
    main = main.replace("65_457", "65_447").replace("65_458", "65_448")
    seam = "         if Header <= 65_470 then"
    if main.count(seam) != 1:
        raise ValueError("missing local comparison dispatch")
    (output / "reference.adb").write_text("with Landin.IR.Local_Reference;\n"
                                         + main.replace(seam, DISPATCH))
    subprocess.run(["gprbuild", "-p", "-P", project], check=True,
                   env=dict(os.environ, REFERENCE_OUTPUT=str(reference.parent)))
    return output / "obj/reference"
