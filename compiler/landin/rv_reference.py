"""Observe RISC-V selection inputs and the private plans it consumes.

Only rows 90 and 91 go back to the Landin planner: writes at each
position and integer registers named outside saves. No locations, saved
sets, frame sizes or acceptance decisions cross that boundary.
"""
import os
import subprocess

from local_reference import HERE, insert

PACKAGE = "Landin.Backend.RiscV"
OBSERVER = PACKAGE + ".Observed"
LEVELS = ("rv64gc", "rv64gc_zba", "rv64gc_xtheadba", "rv64gc_zba_xtheadba",
          "rv64gc_zkn", "rv64gcv_zvkn", "rv32imc", "rv32imac", "rv32imac_zbb_zbkb")

DISPATCH = """                  if RV_Plans then
                     declare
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
                                 if not Landin.Backend.RiscV
                                   .Frame_Is_Addressable
                                   (U, Id, Facts, Options)
                                 then
                                    Number (0);
                                    OK := False;
                                 else
                                    Number (1);
                                    Number (Boolean'Pos
                                      (Landin.Backend.RiscV.Observed
                                       .Frame_Fits_Firmware_Stack
                                         (U, Id, Facts, 4_096)));
                                 end if;
                                 Put (ASCII.LF);
                              end if;
                           end;
                        end loop;
                        if OK then
                           Landin.Backend.RiscV.Observed.Emit
                             (U, Data, P.Identities (Work).all, Facts,
                              Options, Text, Report, Number'Access,
                              Put'Access, Level => Level);
                        end if;
                     end;
                     return;
                  end if;
"""

TRACE = """      First_Pass : Boolean := False;
      Check_Frame : Boolean := False;

      procedure Observe_Mask (Tag : Natural; Mask : Register_Mask);
      procedure Observe_Mask (Tag : Natural; Mask : Register_Mask) is
         Rest : Register_Mask := Mask;
      begin
         Trace (Tag);
         for J in 1 .. 4 loop
            Trace (Natural (Rest mod 65_536));
            Rest := Rest / 65_536;
         end loop;
         EOL (ASCII.LF);
      end Observe_Mask;

      procedure Observe_Writes;
      procedure Observe_Writes is
      begin
         if Recording /= null then
            for Mask of Recording.all loop
               Observe_Mask (90, Mask);
            end loop;
         end if;
      end Observe_Writes;

      procedure Observe_Names (Set : Register_Names);
      procedure Observe_Names (Set : Register_Names) is
         Mask : Register_Mask := 0;
      begin
         for J in Set'Range loop
            if Set (J) then
               Mask := Mask or Bit (J);
            end if;
         end loop;
         Observe_Mask (91, Mask);
      end Observe_Names;

      procedure Observe_Plan
        (Id : Landin.IR.Item_Id; Plan : Allocation_Plan;
         Stack : Landin.Targets.Byte_Count);
      procedure Observe_Plan
        (Id : Landin.IR.Item_Id; Plan : Allocation_Plan;
         Stack : Landin.Targets.Byte_Count)
      is
         package I renames Landin.IR;
         F : constant Frame :=
           Frame_For (Of_Unit, Id, Facts, Options, Plan, 16#7fff_ffff#);
         Saved : Natural := 0;
      begin
         Trace (84);
         Trace (Natural (Id));
         Trace (Plan.Homes);
         Trace (Natural (Spill_Bytes (F)));
         Trace (Save_Count (Plan.Saves));
         Trace (Natural (Save_Bytes (F)));
         Trace (Natural (Extent (F)));
         Trace (Natural (Stack - Extent (F) - 16));
         Trace (Natural (Stack / 65_536));
         Trace (Natural (Stack mod 65_536));
         Trace (Held_Count (Plan.Held));
         Trace (Boolean'Pos (Check_Frame));
         Trace (Boolean'Pos (Stack - Extent (F) - 16 > Unchecked_Bytes));
         Trace (Natural (Limit_Margin));
         EOL (ASCII.LF);
         for Reg in Plan.Saves'Range loop
            if Plan.Saves (Reg) then
               Saved := Saved + 1;
               Trace (85);
               Trace (Reg);
               Trace (Natural (Save_Offset (F, Saved)));
               EOL (ASCII.LF);
            end if;
         end loop;
         for K in 1 .. Natural (Plan.Slots.Length) loop
            declare
               S : constant Slot_Location := Plan.Slots (K);
            begin
               Trace (86);
               Trace (S.Register);
               Trace (S.High);
               Trace (Natural (S.From));
               Trace (Natural (S.Through));
               Trace (S.Live_From);
               Trace (S.Live_Through);
               Trace (S.Gap_From);
               Trace (S.Gap_Through);
               Trace (S.Save_In);
               Trace (S.Restore_In);
               Trace (Boolean'Pos (S.Unused));
               Trace (Boolean'Pos (Has_Slot_Home (F, I.Slot_Id (K))));
               Trace (Natural (Slot_Offset (F, I.Slot_Id (K))));
               EOL (ASCII.LF);
            end;
         end loop;
         for K in 1 .. Natural (Plan.Values.Length) loop
            declare
               V : constant Value_Location := Plan.Values (K);
            begin
               Trace (87);
               Trace (V.Register);
               Trace (V.High);
               Trace (V.Home);
               Trace (Landin.Targets.Bytes (V.Size));
               Trace (V.Live_From);
               Trace (V.Live_Through);
               Trace (Boolean'Pos (V.Address_Required));
               Trace (Boolean'Pos (V.Replaces));
               Trace (Boolean'Pos (V.Wanted));
               Trace (Natural (Value_Offset (F, I.Value_Id (K))));
               EOL (ASCII.LF);
            end;
         end loop;
      end Observe_Plan;

"""

CARRIERS = """         procedure Observe_Carriers
           (Value : Landin.IR.Value_Id; Places : Carrier_Array;
            Kind : Landin.Types.Type_Kind; Offset, Failure : Natural);
         procedure Observe_Carriers
           (Value : Landin.IR.Value_Id; Places : Carrier_Array;
            Kind : Landin.Types.Type_Kind; Offset, Failure : Natural) is
         begin
            if First_Pass then
               Trace (82);
               Trace (Natural (Value));
               Trace (Offset);
               Trace (Failure);
               Trace (Natural (Carrier_Bytes (Places)));
               Trace (Boolean'Pos (Kind in Landin.Types.Scalar_Name));
               Trace (Boolean'Pos
                 (Kind in Landin.Types.Scalar_Name and then Pairs
                  and then Size_Of (Kind, Facts) = Landin.Targets.Byte_8));
               EOL (ASCII.LF);
               for K in Places'Range loop
                  Trace (83);
                  Trace (K);
                  Trace (Places (K).Register);
                  Trace (Natural (Places (K).Stack_At));
                  Trace (Boolean'Pos (Places (K).Pair));
                  if Value = Landin.IR.No_Value then
                     declare
                        S : constant Landin.IR.Slot_Id :=
                          Landin.IR.Nth_Parameter (Of_Unit, Item, K);
                     begin
                        Trace (Natural (S));
                        Trace (Natural
                          (Landin.IR.In_Place_Home (Of_Unit, Item, S)));
                        Trace (Boolean'Pos
                          (Landin.IR.Is_Aggregate (Of_Unit, Item, S)
                           or else Landin.IR.Is_Array (Of_Unit, Item, S)));
                     end;
                  else
                     Trace (Natural (Landin.IR.Nth_Operand
                       (Of_Unit, Item, Value, K + Offset)));
                  end if;
                  EOL (ASCII.LF);
               end loop;
            end if;
         end Observe_Carriers;

"""


def replace_once(text, marker, value):
    if text.count(marker) != 1:
        raise ValueError(f"expected one Ada observation point at {marker!r}")
    return text.replace(marker, value)


def instrument(body):
    body = replace_once(body, "Landin.IR.Firmware_Profile (Of_Unit).Stack_Size;", "Budget;")
    for marker, code in (
        ("      Limit_Offset : constant String :=", TRACE),
        ("         Reserve (Extent (Layout));", """         Check_Frame := not Landin.Backend.Call_Free (Of_Unit, Item)
           or else Calls_Helper or else Extent (Layout) > Unchecked_Bytes;
"""),
        ("         function Argument_Register (Ordinal", CARRIERS),
        ("               for Index in 1 .. Parameters loop", """               Observe_Carriers
                 (Landin.IR.No_Value, Places, Result, 0, 0);
"""),
        ("                     if Checks and then Bytes > Unchecked_Bytes then", """                     Observe_Carriers
                       (Value, Places, Landin.IR.Result_Of
                          (Of_Unit, Item, Value), Offset,
                        Natural (Landin.IR.Failure_Slot_Of
                          (Of_Unit, Item, Value)));
"""),
        ("                  Emit_Routine\n                    (Item, Homes,", """                  First_Pass := True;
                  Trace (81);
                  Trace (Index);
                  Trace (Natural (16 - 2 * Word));
                  Trace (Natural (16 - Word));
                  EOL (ASCII.LF);
"""),
        ("                  if Recording /= null then\n                     declare\n                        Placed", """                  First_Pass := False;
                  Observe_Writes;
"""),
        ("                           if Holds (Placed,", "                           Observe_Writes;\n"),
        ("                        for Number in 9 .. 27 loop\n                           if Number in", "                        Observe_Names (Named);\n"),
        ("                              if Kept and then Recording", """                              Observe_Names (Again);
                              Observe_Writes;
"""),
        ("                  Landin.Build_Reports.Append (Report, Pending);",
         "                  Observe_Plan (Item, Chosen, Pending.Stack_Bytes);\n"),
    ):
        body = insert(body, marker, code)
    return insert(body, "\n            case Op is", """
            if First_Pass and then Op in Landin.IR.Leave | Landin.IR.Fail
            then
               Trace (88);
               Trace (Natural (Value));
               Trace (31);
               if Op = Landin.IR.Fail then
                  Trace (Natural (Operand (1)));
               elsif Is_C_Item (Item) then
                  Trace (0);
               elsif Result in Landin.Types.Scalar_Name then
                  Trace (Natural (Operand (1)));
                  Trace (10);
                  Trace (if Pairs and then Size_Of (Result, Facts)
                         = Landin.Targets.Byte_8 then 11 else 0);
               elsif Result in Landin.Types.Aggregate |
                 Landin.Types.Fixed_Array
               then
                  Trace (Natural (Landin.IR.Result_Slot
                    (Of_Unit, Item)));
                  Trace (Natural (Landin.IR.Nth_Parameter
                    (Of_Unit, Item, 1)));
               else
                  Trace (0);
               end if;
               EOL (ASCII.LF);
            end if;
""")


def before_condition(text, old, new):
    return replace_once(text, "if " + old, "if " + new + "elsif " + old)


def build(output, reference):
    output.mkdir()
    project = output / "observed.gpr"
    project.write_text(f'''project Observed extends "{HERE / 'reference.gpr'}" is
   for Source_Dirs use (".");
   for Object_Dir use "obj";
end Observed;
''')
    for ext in ("ads", "adb"):
        source = (HERE.parent / f"ada/src/backend/landin-backend-riscv.{ext}").read_text()
        source = replace_once(source, "      Facts : Landin.Targets.Target_Facts) return Boolean",
                                "      Facts : Landin.Targets.Target_Facts;\n"
                                "      Budget : Landin.Targets.Byte_Count) return Boolean")
        source = insert(source, "      Hosted_Entry : Landin.IR.Item_Id :=", """      Trace : access procedure (N : Natural);
      EOL : access procedure (Ch : Character);
""")
        if ext == "adb":
            source = instrument(source)
        for suffix in (" is", ";"):
            source = source.replace(PACKAGE + suffix, OBSERVER + suffix)
        (output / f"landin-backend-riscv-observed.{ext}").write_text(source)
    main = (HERE / "reference.adb").read_text()
    main = insert(main, "   Target_Plans : constant", """   RV_Plans : constant Boolean := Tag in 64_271 .. 64_297;
""")
    main = before_condition(main, "Target_Plans then 65_385",
                  "RV_Plans then 65_363 - (64_297 - Tag) mod 3\n      ")
    main = before_condition(main, "Tag = 64_305 then Landin.Targets.Linux_RV64",
                  "RV_Plans and Tag >= 64_280 then Landin.Targets.Linux_RV64\n"
                  "                elsif RV_Plans then Landin.Targets.RV32\n                ")
    levels = "".join(f'                     when {i} => L.Level_Named (Facts, "{name}"),\n'
                     for i, name in enumerate(LEVELS))
    main = before_condition(main, "not Allocating then L.Default_Level (Facts)",
                  "RV_Plans then\n                 (case (64_297 - Tag) / 3 is\n"
                  + levels + "                     when others => raise Program_Error)\n               ")
    main = insert(main, "                  --  arm_reference.py inserts", DISPATCH)
    (output / "reference.adb").write_text(f"with {OBSERVER};\n" + main)
    subprocess.run(["gprbuild", "-p", "-P", project], check=True,
                   env=dict(os.environ, REFERENCE_OUTPUT=str(reference.parent)))
    return output / "obj/reference"
