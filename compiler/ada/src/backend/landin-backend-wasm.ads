--  Core WebAssembly, WASI preview 1 and browser shared-memory modules.
--  The buffer is the final binary image.
with Ada.Strings.Unbounded;
with Landin.Build_Reports;
with Landin.Panics;
with Landin.Resolution;
with Landin.Source.Names;

package Landin.Backend.Wasm is
   Image_Too_Large : exception;
   Routine_Too_Large : exception;

   --  Decoder counts exclude the table default and body length prefix.
   type Decoder_Field is (Branch_Targets, Data_Segments, Function_Bytes);
   procedure Check_Decoder_Limit (Field : Decoder_Field; Count : Natural);

   function Frame_Fits
     (U : IR.Unit; Item : IR.Item_Id) return Boolean;

   procedure Emit
     (U : IR.Unit; Main : IR.Item_Id; Kept : Kept_Entries;
      Meanings : Resolution.Table; Names : Source.Names.Table;
      Panic : access constant Landin.Panics.Plan;
      Binary : out Ada.Strings.Unbounded.Unbounded_String;
      Report : in out Landin.Build_Reports.Report;
      Machine : Targets.Target_Facts := Targets.Wasm32);
end Landin.Backend.Wasm;
