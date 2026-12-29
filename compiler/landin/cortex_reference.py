"""Instrument a private child of the Ada Cortex-M emitter, leaving it in production."""
import os
import subprocess

from local_reference import HERE, insert
from rv_reference import before_condition, replace_once

PACKAGE = "Landin.Backend.Cortex_M"
OBSERVER = PACKAGE + ".Observed"
PROFILES = (("armv6-m", "M0"), ("armv7-m", "M3"), ("armv7e-m", "M7"),
            ("armv7e-m", "M7-vfp"), ("armv8-m.main", "M33"))

DISPATCH = """                  if Cortex then
                     declare
                        package C renames Landin.Backend.Cortex_M.Observed;
                        Text : Ada.Strings.Unbounded.Unbounded_String;
                        OK : Boolean := True;
                     begin
                        for J in 1 .. U.Item_Count loop
                           declare
                              Id : constant I.Item_Id := I.Item_Id (J);
                           begin
                              if U.Block_Count (Id) > 0
                                and then I."=" (U.Kind_Of (Id), I.Routine)
                              then
                                 Number (80);
                                 Number (J);
                                 if C.Frame_Is_Addressable
                                   (U, Id, Facts, Options)
                                 then
                                    Number (1);
                                    Number (Boolean'Pos
                                      (C.Frame_Fits_Firmware_Stack
                                         (U, Id, Facts)));
                                 else
                                    Number (0);
                                    OK := False;
                                 end if;
                                 Put (ASCII.LF);
                              end if;
                           end;
                        end loop;
                        if OK then
                           C.Emit (U, Data, P.Identities (Work).all, Facts,
                                   Options, Text, Report, Number'Access,
                                   Put'Access, Level => Level);
                           Put (ASCII.LF);
                           declare
                              Rendered : constant String :=
                                Ada.Strings.Unbounded.To_String (Text);
                           begin
                              for Ch of Rendered loop
                                 Put (Ch);
                              end loop;
                           end;
                        end if;
                     end;
                     return;
                  end if;
"""

CALLS = """      procedure Observe (Item : Landin.IR.Item_Id);
      procedure Observe (Item : Landin.IR.Item_Id) is
         package I renames Landin.IR;
         package A renames Arm32_ABI;
         Entry_Plan : constant A.Plan := A.Signature_Plan
           (Of_Unit, I.Signature_Of (Of_Unit, Item), Facts);
         procedure Move (V : I.Value_Id; P : A.Plan);
         procedure Move (V : I.Value_Id; P : A.Plan) is
            Offset : Natural := 0;
            Failure : I.Slot_Id := I.No_Slot;
            Staged : constant Boolean :=
              (for some Arg of P.Arguments =>
                 Arg.Shape.Composite and not Arg.Shape.Indirect
                 and Arg.Core_Count > 0);
            function Source (K : Positive) return Natural is
              (if V = I.No_Value then
                  Natural (I.Nth_Parameter (Of_Unit, Item, K))
               else Natural (I.Nth_Operand (Of_Unit, Item, V, K + Offset)));
         begin
            if V /= I.No_Value then
               Failure := I.Failure_Slot_Of (Of_Unit, Item, V);
               Offset := Boolean'Pos
                 (I.Op_Of (Of_Unit, Item, V) = I.Indirect_Call);
            end if;
            Trace (82);
            Trace (Natural (V));
            Trace (4 * Offset);
            Trace (Natural (Failure));
            Trace (P.Core_Used);
            Trace (Natural (P.Stack_Bytes));
            Trace (if V = I.No_Value or Staged
                   then (P.Core_Used + 1) / 2 * 8 else 0);
            Trace (Boolean'Pos (P.VFP));
            EOL (ASCII.LF);
            for K in 0 .. P.Count loop
               declare
                  L : constant A.Location :=
                    (if K = 0 then P.Result else P.Arguments (K));
                  N : constant Natural :=
                    K + Boolean'Pos (P.Result.Shape.Composite);
               begin
                  Trace (83);
                  Trace (K);
                  Trace (if N = 0 then 0 else Source (N));
                  Trace (L.First_Core);
                  Trace (L.Core_Count);
                  Trace (L.First_VFP);
                  Trace (L.VFP_Count);
                  Trace (Natural (L.Stack_At));
                  Trace (Natural (L.Stack_Bytes));
                  Trace (A.Extension'Pos (L.Shape.Extend));
                  EOL (ASCII.LF);
               end;
            end loop;
         end Move;
      begin
         Trace (81);
         Trace (Natural (Item));
         EOL (ASCII.LF);
         Move (I.No_Value, Entry_Plan);
         for J in 1 .. I.Value_Count (Of_Unit, Item) loop
            declare
               V : constant I.Value_Id := I.Value_Id (J);
               Op : constant I.Opcode := I.Op_Of (Of_Unit, Item, V);
            begin
               if Op in I.Call | I.Indirect_Call then
                  Move (V, A.Call_Plan (Of_Unit, Item, V, Facts));
               elsif Op in I.Leave | I.Fail then
                  Trace (88);
                  Trace (J);
                  Trace (A.Error_Register);
                  Trace (Boolean'Pos (Op = I.Fail));
                  Trace (if Op = I.Fail or else I.Result_Of (Of_Unit, Item)
                           in Landin.Types.Scalar_Name
                         then Natural (I.Nth_Operand (Of_Unit, Item, V, 1))
                         elsif Entry_Plan.Result.Shape.Composite
                         then Natural (I.Result_Slot (Of_Unit, Item))
                         else 0);
                  EOL (ASCII.LF);
               end if;
            end;
         end loop;
      end Observe;

"""

# Only 90 and 91 are inputs to the reader. Each pass, including the
# initial all-homes emission and any retries, has its own observations.
EFFECTS = """               Trace (91);
               Trace (Boolean'Pos (Call_Free (Text)));
               for Used of Used_Low loop
                  Trace (Boolean'Pos (Used));
               end loop;
               EOL (ASCII.LF);
"""

FRAME = """            if Recording /= null then
               for Mask of Recording.all loop
                  Trace (90);
                  Trace (Natural (Mask / 65_536));
                  Trace (Natural (Mask mod 65_536));
                  EOL (ASCII.LF);
               end loop;
            end if;
            declare
               package I renames Landin.IR;
               procedure Bytes (N : Landin.Targets.Byte_Count);
               procedure Bytes (N : Landin.Targets.Byte_Count) is
               begin
                  Trace (Natural (N / 65_536));
                  Trace (Natural (N mod 65_536));
               end Bytes;
            begin
               Trace (84);
               Trace (Natural (Item));
               Trace (Boolean'Pos (Leaf));
               Trace (Kept);
               Trace (Natural (Limit_Margin));
               Trace (Natural (Home_Bytes));
               Trace (Saved_Run.Low);
               Trace (Saved_Run.High);
               Trace (Natural (High_Save));
               Trace (Natural (Deepest_Below));
               Trace (Natural (Counts.Save_Bytes));
               Trace (Counts.Spill_Count);
               Trace (Natural (Counts.Spill_Bytes));
               Bytes (Extent (Layout));
               Bytes (Counts.Frame_Bytes);
               Bytes (Counts.Stack_Bytes);
               for Reg in 4 .. 7 loop
                  Trace (Boolean'Pos (not Leaf or Saving_Low (Reg)));
               end loop;
               EOL (ASCII.LF);
               for K in 1 .. I.Slot_Count (Of_Unit, Item) loop
                  declare
                     S : Slot_Location;
                  begin
                     if Registers /= null then
                        S := Registers.Slots (K);
                     end if;
                     Trace (86);
                     Trace (S.Register);
                     Trace (S.Second);
                     Trace (S.Live_From);
                     Trace (S.Live_Through);
                     Trace (Boolean'Pos
                       (Has_Slot_Home (Layout, I.Slot_Id (K))));
                     Bytes (Slot_Offset (Layout, I.Slot_Id (K)));
                     EOL (ASCII.LF);
                  end;
               end loop;
               for K in 1 .. I.Value_Count (Of_Unit, Item) loop
                  declare
                     V : Value_Location;
                  begin
                     if Registers /= null then
                        V := Registers.Values (K);
                     end if;
                     Trace (87);
                     Trace (V.Register);
                     Trace (V.Second);
                     Trace (V.Live_From);
                     Trace (V.Live_Through);
                     Trace (Boolean'Pos (V.Replaces));
                     Bytes (Value_Offset (Layout, I.Value_Id (K)));
                     EOL (ASCII.LF);
                  end;
               end loop;
            end;
"""


def build(output, reference):
    output.mkdir()
    project = output / "observed.gpr"
    project.write_text(f'''project Observed extends "{HERE / 'reference.gpr'}" is
   for Source_Dirs use (".");
   for Object_Dir use "obj";
end Observed;
''')
    for ext in ("ads", "adb"):
        source = (HERE.parent / f"ada/src/backend/landin-backend-cortex_m.{ext}").read_text()
        source = insert(source, "      Hosted_Entry : Landin.IR.Item_Id :=", """      Trace : access procedure (N : Natural);
      EOL : access procedure (Ch : Character);
""")
        if ext == "adb":
            source = insert(source, "      procedure Emit_Routine\n        (Item : Landin.IR.Item_Id; Layout : Frame; Probe : Boolean := True;\n         Leaf : Boolean := False; Saves : Low_Set := [others => True];\n         Registers : access constant Register_Plan := null);", CALLS)
            source = insert(source, "                  if Options.Optimize /= Landin.Optimization.None\n                    and then Landin.IR.Signature_Machine", "                  Observe (Item);\n")
            source = insert(source, "               --  No byte positions survive", EFFECTS)
            source = insert(source, "            Landin.Backend.Site_Counts.Fill (Counted, Counts);", FRAME)
        for suffix in (" is", ";"):
            source = source.replace(PACKAGE + suffix, OBSERVER + suffix)
        (output / f"landin-backend-cortex_m-observed.{ext}").write_text(source)
    main = (HERE / "reference.adb").read_text()
    main = insert(main, "   Target_Plans : constant", """   Cortex : constant Boolean := Tag in 64_181 .. 64_195;
   CPU : constant Natural := (if Cortex then (64_195 - Tag) / 3 else 0);
""")
    main = before_condition(main, "Target_Plans then 65_385",
                            "Cortex then 65_363 - (64_195 - Tag) mod 3\n      ")
    main = before_condition(main, "Tag = 64_305 then Landin.Targets.Linux_RV64",
                            "Cortex then Landin.Targets.Cortex_M\n                ")
    levels = "".join(f'             when {i} => Landin.Targets.Levels.Level_Named\n               (Facts, "{name}"),\n'
                     for i, (name, _) in enumerate(PROFILES))
    main = replace_once(main, "Work : aliased P.Compilation := P.Create (Facts);",
        """Work : aliased P.Compilation := P.Create
        (Facts, (if Cortex then
           (case CPU is
""" + levels + """             when others => raise Program_Error)
         else Landin.Targets.Levels.Default_Level (Facts)));""")
    main = before_condition(main, "not Allocating then L.Default_Level (Facts)",
                            "Cortex then P.Level (Work)\n               ")
    main = insert(main, "      Checker.Run (Work, Outcome);", """      if Cortex then
         declare
            package F renames Landin.Targets.Firmware;
         begin
            Landin.Configuration.Set_Profile
              (P.Configurations (Work).all,
               (Core => (case CPU is
                            when 0 => F.Cortex_M0,
                            when 1 => F.Cortex_M3,
                            when 2 | 3 => F.Cortex_M7,
                            when others => F.Cortex_M33),
                Float => (if CPU = 3 then F.FPv5_D16
                          else F.No_Float_Unit),
                Stack_Size => 4_096, others => <>));
         end;
      end if;
""")
    main = insert(main, "                  --  arm_reference.py inserts", DISPATCH)
    (output / "reference.adb").write_text(f"with {OBSERVER};\n" + main)
    subprocess.run(["gprbuild", "-p", "-P", project], check=True,
                   env=dict(os.environ, REFERENCE_OUTPUT=str(reference.parent)))
    return output / "obj/reference"
