--  Freestanding core WebAssembly. The buffer is the final binary image.
with Ada.Strings.Unbounded;
with Landin.Build_Reports;
with Landin.Panics;
with Landin.Resolution;
with Landin.Source.Names;

package Landin.Backend.Wasm is
   Image_Too_Large : exception;
   Routine_Too_Large : exception;

   function Frame_Fits
     (U : IR.Unit; Item : IR.Item_Id) return Boolean;

   procedure Emit
     (U : IR.Unit; Main : IR.Item_Id; Kept : Kept_Entries;
      Meanings : Resolution.Table; Names : Source.Names.Table;
      Panic : access constant Landin.Panics.Plan;
      Binary : out Ada.Strings.Unbounded.Unbounded_String;
      Report : in out Landin.Build_Reports.Report);
end Landin.Backend.Wasm;
