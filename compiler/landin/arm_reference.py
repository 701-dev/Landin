"""Observe the private arm64 allocator without changing the shipped emitter."""
import os
import subprocess

from local_reference import HERE, insert

PACKAGE = "Landin.Backend.Arm64"
OBSERVER = PACKAGE + ".Observed"
PROFILE = """   procedure Observe
     (U : Landin.IR.Unit;
      Id : Landin.IR.Item_Id;
      Facts : Landin.Targets.Target_Facts;
      Options : Landin.Optimization.Options;
      Number : access procedure (N : Natural);
      Put : access procedure (Ch : Character))"""

BODY = PROFILE + """
   is
      package I renames Landin.IR;
      Plan : constant Allocation_Plan := Allocate (U, Id, Facts, Options);
      F : constant Frame :=
        Frame_For (U, Id, Facts, Options, Plan, 16#7fff_ffff#);
      Saved : Natural := 0;

      procedure Location (Reg, Home, Width : Natural);
      procedure Location (Reg, Home, Width : Natural) is
      begin
         Number (if Reg = No_Register then Boolean'Pos (Home /= 0)
                 elsif Reg in Float_Register then 3 else 2);
         Number (Width);
         Number (if Reg = No_Register then 0 else Reg + 1);
         Number (Home);
      end Location;
   begin
      Number (45);
      Number (Natural (Id));
      Number (U.Slot_Count (Id));
      Number (U.Value_Count (Id));
      Number (Plan.Homes);
      Number (Natural (Spill_Bytes (F)));
      Number (Save_Count (Plan.Saves));
      Number (Natural (Save_Bytes (F)));
      Number (Natural (Extent (F)));
      for Reg in Register_Number loop
         if Plan.Saves (Reg) then
            Saved := Saved + 1;
            Number (Natural (Save_Offset (F, Saved)));
         elsif Reg in Saved_General | Saved_Float then
            Number (0);
         end if;
      end loop;
      for Held of Plan.Held loop
         Number (Boolean'Pos (Held));
      end loop;
      Put (ASCII.LF);
      for K in 1 .. U.Slot_Count (Id) loop
         declare
            S : constant I.Slot_Id := I.Slot_Id (K);
            Loc : constant Slot_Location := Plan.Slots (K);
         begin
            Number (46);
            Location (Loc.Register, (if Has_Slot_Home (F, S) then K else 0),
                      (if Loc.Vector then 16 else 0));
            Number (Natural (Loc.From));
            Number (Natural (Loc.Through));
            Number (Boolean'Pos (Loc.Unused));
            Number (Boolean'Pos (Loc.Omitted));
            Number (Natural (Slot_Offset (F, S)));
            Put (ASCII.LF);
         end;
      end loop;
      for K in 1 .. U.Slot_Count (Id) loop
         declare
            S : constant I.Slot_Id := I.Slot_Id (K);
            Count : constant Natural :=
              (if not Has_Slot_Home (F, S) then 0
               elsif U.Is_Aggregate (Id, S) then U.Slot_Field_Count (Id, S)
               elsif U.Is_Array (Id, S) then Natural
                 (I.Element_Total'Min (2, U.Slot_Array_Length (Id, S)))
               else 0);
         begin
            for Field in 1 .. Count loop
               Number (50);
               Number (K);
               Number (Field);
               Number (Natural (Field_Offset
                 (U, Id, F, S, I.Part_Position (Field), Facts)));
               Put (ASCII.LF);
            end loop;
         end;
      end loop;
      for K in 1 .. U.Value_Count (Id) loop
         declare
            Loc : constant Value_Location := Plan.Values (K);
         begin
            Number (47);
            Location (Loc.Register, Loc.Home, Landin.Targets.Bytes (Loc.Size));
            Number (Boolean'Pos (Loc.Address_Required));
            Number (Loc.Indexed);
            Number (Boolean'Pos (Loc.Omitted));
            Number (Natural (Value_Offset (F, I.Value_Id (K))));
            Put (ASCII.LF);
         end;
      end loop;
   end Observe;

"""

DISPATCH = """                  if Header < 65_244 then
                     for J in 1 .. U.Item_Count loop
                        if U.Block_Count (I.Item_Id (J)) > 0 then
                           if not Landin.Backend.Arm64.Frame_Is_Addressable
                                (U, I.Item_Id (J), Facts, Options)
                           then
                              Number (51);
                              Number (J);
                              Put (ASCII.LF);
                           else
                              Landin.Backend.Arm64.Observed.Observe
                                (U, I.Item_Id (J), Facts, Options,
                                 Number'Access, Put'Access);
                           end if;
                        end if;
                     end loop;
                     return;
                  end if;
"""


def build(output, reference):
    output.mkdir()
    project = output / "observed.gpr"
    project.write_text(f'''project Observed extends "{HERE / 'reference.gpr'}" is
   for Source_Dirs use (".");
   for Object_Dir use "obj";
end Observed;
''')
    for ext, addition in (("ads", PROFILE + ";\n\n"), ("adb", BODY)):
        source = (HERE.parent / f"ada/src/backend/landin-backend-arm64.{ext}").read_text()
        source = insert(source, f"end {PACKAGE};", addition)
        for suffix in (" is", ";"):
            source = source.replace(PACKAGE + suffix, OBSERVER + suffix)
        (output / f"landin-backend-arm64-observed.{ext}").write_text(source)
    main = insert((HERE / "reference.adb").read_text(),
                  "                  --  arm_reference.py inserts the arm64 observer here.", DISPATCH)
    (output / "reference.adb").write_text(f"with {OBSERVER};\n" + main)
    subprocess.run(["gprbuild", "-p", "-P", project], check=True,
                   env=dict(os.environ, REFERENCE_OUTPUT=str(reference.parent)))
    return output / "obj/reference"
