"""Observe Ada RISC-V plans and final assembly for source-only comparisons."""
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
                        Main : I.Item_Id := I.No_Item;
                        Panic : aliased Landin.Panics.Plan;
                        Problem : Ada.Strings.Unbounded.Unbounded_String;
                        Info : aliased Landin.Debugging.Information
                          (P.Trees (Work), P.Sources (Work));
                     begin
                        if RV_Hosted then
                           Landin.Panics.Prepare (Work, Panic, Problem);
                           if Ada.Strings.Unbounded.Length (Problem) > 0 then
                              raise Program_Error with
                                Ada.Strings.Unbounded.To_String (Problem);
                           end if;
                        end if;
                        if RV_Debug then
                           for J in 1 .. P.Source_Count (Work) loop
                              Info.Append (P.Source
                                (Work, P.Nth_Source (Work, J)));
                           end loop;
                        end if;
                        for J in 1 .. U.Item_Count loop
                           declare
                              Id : constant I.Item_Id := I.Item_Id (J);
                           begin
                              if U.Block_Count (Id) > 0
                                and then I."=" (U.Kind_Of (Id), I.Routine)
                              then
                                 if RV_Hosted then
                                    declare
                                       D : constant I.Declaration_Id :=
                                         U.Declares (Id);
                                    begin
                                       if Natural (D) /= 0
                                         and then Data.Module_Path_Of (D) = ""
                                         and then P.Identities (Work).Spelling
                                           (Data.Name_Of (D)) = "main"
                                       then
                                          Main := Id;
                                       end if;
                                    end;
                                 end if;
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
                              Put'Access, Hosted_Entry => Main,
                              Debug => (if RV_Debug then Info'Access
                                        else null),
                              Panic => (if RV_Hosted then Panic'Access
                                        else null), Level => Level);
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

TRACE = """      First_Pass : Boolean := False;
      Check_Frame : Boolean := False;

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
"""),
        ("                  Landin.Build_Reports.Append (Report, Pending);",
         """                  if Pending.Naked then
                     if Pending.Stack_Bytes /= 0 then
                        raise Program_Error with "naked entry reserves stack";
                     end if;
                     Trace (84);
                     Trace (Index);
                     for Field in 1 .. 11 loop
                        Trace (0);
                     end loop;
                     Trace (Natural (Limit_Margin));
                     EOL (ASCII.LF);
                  else
                     Observe_Plan (Item, Chosen, Pending.Stack_Bytes);
                  end if;
"""),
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
    main = insert(main, "   Target_Plans : constant", """   RV_Hosted : constant Boolean := Tag in 64_196 .. 64_243;
   RV_Plans : constant Boolean := RV_Hosted or Tag in 64_271 .. 64_297;
   RV_Debug : constant Boolean :=
     RV_Hosted and then (64_243 - Tag) mod 8 >= 4;
   RV_CPU : constant Natural :=
     (if RV_Hosted then (64_243 - Tag) / 8
      elsif RV_Plans then (64_297 - Tag) / 3 else 0);
   RV_Profile : constant Natural :=
     (if RV_Hosted then (64_243 - Tag) mod 4
      elsif RV_Plans then (64_297 - Tag) mod 3 else 0);
""")
    main = before_condition(main, "Target_Plans then 65_385",
                  "RV_Plans then 65_363\n        - (if RV_Profile = 3 then 1 else RV_Profile)\n      ")
    main = before_condition(main, "Tag = 64_305 then Landin.Targets.Linux_RV64",
                  "RV_Plans and RV_CPU < 6 then Landin.Targets.Linux_RV64\n"
                  "                elsif RV_Plans then Landin.Targets.RV32\n                ")
    # Checking needs the selected ISA too. Otherwise RV32IMAC rejects
    # read-modify-write operations before selection ever sees them.
    levels = "".join(f'             when {i} => Landin.Targets.Levels.Level_Named\n               (Facts, "{name}"),\n'
                     for i, name in enumerate(LEVELS))
    main = replace_once(main, "Work : aliased P.Compilation := P.Create (Facts);",
        """Work : aliased P.Compilation := P.Create
        (Facts, (if RV_Plans then
           (case RV_CPU is
""" + levels + """             when others => raise Program_Error)
         else Landin.Targets.Levels.Default_Level (Facts)));""")
    main = before_condition(main, "not Allocating then L.Default_Level (Facts)",
                            "RV_Plans then P.Level (Work)\n               ")
    main = replace_once(main, " Keep_Locals => Profile = 5);",
                        "\n               Keep_Locals => Profile = 5 or RV_Debug);")
    main = replace_once(main, "when 0 | 3 => O.Off,",
                        "when 0 | 3 => O.Off,\n                     when 1 =>\n                       (if RV_Profile = 3 then O.Off else O.Auto),")
    main = insert(main, "                  --  arm_reference.py inserts", DISPATCH)
    (output / "reference.adb").write_text(f"with {OBSERVER};\nwith Landin.Panics;\n" + main)
    subprocess.run(["gprbuild", "-p", "-P", project], check=True,
                   env=dict(os.environ, REFERENCE_OUTPUT=str(reference.parent)))
    return output / "obj/reference"
