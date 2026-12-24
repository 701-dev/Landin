with Ada.Containers.Indefinite_Hashed_Maps;
with Ada.Strings.Hash;
with Landin.Backend.Scalar_Images;
with Landin.Backend.Work_Arrays;
with Landin.IR.Shape_Measurement;
with Landin.Memory;
with Landin.Packed;
with Landin.Targets.Packed;

package body Landin.Backend.Wasm is
   use Ada.Strings.Unbounded;
   use Landin.IR;
   use Landin.Types;
   use type IR.Declaration_Id;
   use type Targets.Byte_Count;
   use type Landin.Packed.Image;

   subtype Buffer is Unbounded_String;
   subtype Bytes is Targets.Byte_Count;
   subtype Bits is Landin.Packed.Image;
   subtype Octet is Natural range 0 .. 255;
   --  The Wasm targets share their data layout and frame rules.
   Facts : constant Targets.Target_Facts := Targets.Wasm32;
   Maximum : constant Bytes := Targets.Maximum_Object_Size (Facts);
   Page : constant Bytes := 65_536;
   Stack_Size : constant Bytes := 128 * Page;
   Panic_Size : constant Bytes := Page;
   --  The browser trampoline leaves the prepared record above the stack.
   Context_Size : constant := 16;
   Entry_Offset : constant := 4;
   Argument_Offset : constant := 8;
   --  Common engine limits on a function's type and activation record.
   Max_Parameters : constant Positive := 1_000;
   Max_Locals : constant Positive := 50_000;

   --  V8 rejects larger values even in otherwise valid core modules.
   procedure Check_Decoder_Limit (Field : Decoder_Field; Count : Natural) is
      Bound : constant Positive :=
        (case Field is
            when Branch_Targets => 65_520,
            when Data_Segments  => 100_000,
            when Function_Bytes => 7_654_321);
   begin
      if Count > Bound then
         raise Routine_Too_Large with
           "wasm32 supports at most" & Bound'Image
           & (case Field is
                 when Branch_Targets =>
                    " entries per branch table. Split the looping routine",
                 when Data_Segments =>
                    " data segments. Group nonzero initializers together",
                 when Function_Bytes =>
                    " bytes per function. Split the routine or reduce"
                    & " repeated static initializers");
      end if;
   end Check_Decoder_Limit;

   package Value_Maps is new Work_Arrays (Natural, Spill_Assignments, 0);

   --  The frame pointer is a Wasm local holding the incoming SP. Values
   --  live in typed locals. Reserve one aligned cell below the slots for
   --  a fallible call's scalar result, even in a zero-slot routine.
   function Frame_Of (U : IR.Unit; Item : Item_Id) return Frame;
   function Frame_Of (U : IR.Unit; Item : Item_Id) return Frame is
      No_Spills : Value_Maps.Buffer (Value_Count (U, Item));
   begin
      return Laid_Out
        (U, Item, Facts, [1 .. Slot_Count (U, Item) => True],
         No_Spills.Data.all, [], [], Stack_Size - 16);
   end Frame_Of;

   function Frame_Fits (U : IR.Unit; Item : Item_Id) return Boolean is
   begin
      return Extent (Frame_Of (U, Item)) <= Stack_Size - 16;
   exception
      when Stack_Limit_Exceeded => return False;
   end Frame_Fits;

   function Pattern (N : Folded) return Bits
     is (if N < 0 then 0 - Bits (-N) else Bits (N));

   procedure Put (B : in out Buffer; N : Octet);
   procedure Put (B : in out Buffer; N : Octet) is
   begin
      Append (B, Character'Val (N));
   end Put;

   procedure Unsigned (B : in out Buffer; N : Natural);
   procedure Unsigned (B : in out Buffer; N : Natural) is
      Rest : Natural := N;
   begin
      while Rest >= 128 loop
         Put (B, Rest mod 128 + 128);
         Rest := Rest / 128;
      end loop;
      Put (B, Rest);
   end Unsigned;

   --  Sign-extend the bit pattern at its target width before taking
   --  groups of seven. The last group must carry its own sign.
   procedure Signed_LEB (B : in out Buffer; N : Bits; Wide : Boolean);
   procedure Signed_LEB (B : in out Buffer; N : Bits; Wide : Boolean) is
      Rest : Bits := N;
      Group : Natural;
   begin
      if not Wide then
         Rest := N and 16#FFFF_FFFF#;
         if Rest >= 2 ** 31 then
            Rest := Rest or 16#FFFF_FFFF_0000_0000#;
         end if;
      end if;
      loop
         Group := Natural (Rest mod 128);
         exit when Rest < 64 or else Rest >= Bits'Last - 63;
         Put (B, Group + 128);
         Rest := Rest / 128
           or (if Rest >= 2 ** 63 then 16#FE00_0000_0000_0000# else 0);
      end loop;
      Put (B, Group);
   end Signed_LEB;

   procedure Little (B : in out Buffer; N : Bits; Size : Positive);
   procedure Little (B : in out Buffer; N : Bits; Size : Positive) is
      Rest : Bits := N;
   begin
      for I in 1 .. Size loop
         Put (B, Natural (Rest mod 256));
         Rest := Rest / 256;
      end loop;
   end Little;

   procedure Sized (B : in out Buffer; Payload : Buffer);
   procedure Sized (B : in out Buffer; Payload : Buffer) is
   begin
      Unsigned (B, Length (Payload));
      Append (B, Payload);
   end Sized;

   --  Both user functions and the private initializer include their
   --  local declarations and final end before the length is prefixed.
   procedure Add_Function (Code : in out Buffer; Payload : Buffer);
   procedure Add_Function (Code : in out Buffer; Payload : Buffer) is
   begin
      Check_Decoder_Limit (Function_Bytes, Length (Payload));
      Sized (Code, Payload);
   end Add_Function;

   W32 : constant := 16#7F#;
   W64 : constant := 16#7E#;
   Single : constant := 16#7D#;
   Double : constant := 16#7C#;
   Empty : constant := 16#40#;
   function Carrier (K : Type_Kind) return Octet
     is (case K is
            when U64 | I64 => W64,
            when F32 => Single,
            when F64 => Double,
            when others => W32);

   function Size (K : Scalar_Name) return Positive
     is (Targets.Bytes (Size_Of (K, Facts)));

   function Signed (K : Type_Kind) return Boolean
     is (K in Integer_Name and then Is_Signed (K));

   package Type_Maps is new Ada.Containers.Indefinite_Hashed_Maps
     (String, Natural, Ada.Strings.Hash, "=");

   procedure Emit
     (U : IR.Unit; Main : Item_Id; Kept : Kept_Entries;
      Meanings : Resolution.Table; Names : Source.Names.Table;
      Panic : access constant Panics.Plan;
      Binary : out Buffer; Report : in out Landin.Build_Reports.Report;
      Machine : Targets.Target_Facts := Targets.Wasm32)
   is
      use type Targets.Target_Facts;
      Wasi : constant Boolean := Machine = Targets.Wasm32_Wasi;
      Browser : constant Boolean := Machine = Targets.Wasm32_Browser;
      Command : constant Boolean := Wasi and then Main /= No_Item;
      subtype Items is Item_Id range 1 .. Item_Id (Item_Count (U));
      subtype Tables is Evidence_Id range
        1 .. Evidence_Id (Evidence_Count (U));
      Atoms : constant Atom_Codes := Ranked (U);
      package Images is new Scalar_Images (Item_Count (U), Facts, Atoms);
      Cache : IR.Shape_Measurement.Layout_Cache;
      Handler : constant Item_Id :=
        (if Panic = null then No_Item else Panics.Handler (Panic.all));
      SP : constant := 0;
      Limit : constant := 1;
      TLS : constant := 2;
      Active : constant := 3;
      Heap : constant := 4;
      TLS_Size : constant := 5;
      type Routine_Kind is (Local_Body, Imported, Memory_Size, Memory_Grow);
      Kinds : array (Items) of Routine_Kind := [others => Local_Body];
      Imports : Buffer;
      Import_Count, Exit_Index, Start_Index : Natural := 0;
      Prepare_Index, Switch_Index : Natural := 0;
      Enter_Index, Init_Index : Natural := 0;
      Functions : array (Items) of Natural := [others => 0];
      Slots : array (Items) of Natural := [others => 0];
      Slots_Used : Natural := 0;
      Addresses : array (Items) of Bytes := [others => 0];
      Evidence : array (Tables) of Bytes := [others => 0];
      Definitions, Segments : Natural := 0;
      Type_Map : Type_Maps.Map;
      Types_Body, Declarations, Code, Data, Section, Repeats : Buffer;
      Copy_Segments : Buffer;
      TLS_Base, Stack_Limit, Heap_Base : Bytes;
      Pages : Natural;

      function Measure (Shape : Field_Shape)
        return Targets.Layouts.Field_Extent
        is (IR.Shape_Measurement.Cached_Field_Extent
              (Cache, U, Shape, Facts, Maximum));

      function Scalar_Result (Sig : Signature_Id) return Boolean
        is (Signature_Result_Count (U, Sig) = 1
            and then Signature_Result (U, Sig).Kind
              not in Aggregate | Fixed_Array);

      function Fallible (Sig : Signature_Id) return Boolean
        is (Signature_Errors (U, Sig) /= No_Atom_Set);

      function Extra (Sig : Signature_Id) return Natural
        is (Boolean'Pos (Fallible (Sig) and then Scalar_Result (Sig)));

      function Type_Index (Key : Buffer) return Natural;
      function Type_Index (Key : Buffer) return Natural is
         Name : constant String := To_String (Key);
      begin
         if not Type_Map.Contains (Name) then
            Type_Map.Insert (Name, Natural (Type_Map.Length));
            Append (Types_Body, Key);
         end if;
         return Type_Map.Element (Name);
      end Type_Index;

      --  Host hooks and the prepared entry take i32 words and return void.
      function Void_Type (Words : Natural) return Natural;
      function Void_Type (Words : Natural) return Natural is
         Key : Buffer;
      begin
         Put (Key, 16#60#);
         Unsigned (Key, Words);
         for I in 1 .. Words loop
            Put (Key, W32);
         end loop;
         Put (Key, 0);
         return Type_Index (Key);
      end Void_Type;

      function Context (Item : Item_Id) return String
        is (if Declares (U, Item) = No_Declaration then ""
            else " in `" & Source.Names.Spelling
              (Names, Resolution.Name_Of (Meanings, Declares (U, Item)))
              & "`");

      function Intern (Sig : Signature_Id; Item : Item_Id) return Natural;
      function Intern (Sig : Signature_Id; Item : Item_Id) return Natural is
         Params : constant Natural := Signature_Parameter_Count (U, Sig);
         Hidden : constant Boolean := Signature_Result_Count (U, Sig) > 0
           and then (Fallible (Sig) or else not Scalar_Result (Sig));
         Total : constant Natural := Params + Boolean'Pos (Hidden);
         Key : Buffer;
      begin
         if Total > Max_Parameters then
            raise Routine_Too_Large with
              "wasm32 supports at most" & Max_Parameters'Image
              & " ABI parameters including any result pointer"
              & Context (Item) & ". Group arguments in a struct";
         end if;
         Put (Key, 16#60#);
         Unsigned (Key, Total);
         if Hidden then
            Put (Key, W32);
         end if;
         for I in 1 .. Params loop
            declare
               P : constant Signature_Part :=
                 Nth_Signature_Parameter (U, Sig, I);
            begin
               Put (Key, (if P.Convention = Inout_Place then W32
                          else Carrier (P.Kind)));
            end;
         end loop;
         if Fallible (Sig) then
            Put (Key, 1);
            Put (Key, W32);
         elsif Scalar_Result (Sig) then
            Put (Key, 1);
            Put (Key, Carrier (Signature_Result (U, Sig).Kind));
         else
            Put (Key, 0);
         end if;
         return Type_Index (Key);
      end Intern;

      procedure Add_Import (Name : String; Index : Natural);
      procedure Add_Import (Name : String; Index : Natural) is
         Namespace : constant String :=
           (if Browser then "landin" else "wasi_snapshot_preview1");
      begin
         Unsigned (Imports, Namespace'Length);
         Append (Imports, Namespace);
         Unsigned (Imports, Name'Length);
         Append (Imports, Name);
         Put (Imports, 0);  --  function
         Unsigned (Imports, Index);
         Import_Count := Import_Count + 1;
      end Add_Import;

      --  Imported functions precede all definitions in the function
      --  index space. Table slots retain their independent IR order.
      procedure Collect_Imports;
      procedure Collect_Imports is
         Prefix : constant String := (if Browser then "__browser_"
                                      else "__wasi_");
         Has_Exit : Boolean := False;
         Has_Prepare, Has_Switch : Boolean := False;
      begin
         for Item in Items loop
            if Kind_Of (U, Item) = Routine and then Is_External (U, Item) then
               declare
                  Name : constant String :=
                    Source.Names.Spelling (Names, Link_Symbol (U, Item));
                  First : constant Positive := Name'First + Prefix'Length;
               begin
                  if Wasi and then Name = "__wasm_memory_size" then
                     Kinds (Item) := Memory_Size;
                  elsif Wasi and then Name = "__wasm_memory_grow" then
                     Kinds (Item) := Memory_Grow;
                  elsif First <= Name'Last
                    and then Name (Name'First .. First - 1) = Prefix
                  then
                     if Name = "__wasi_proc_exit" then
                        Has_Exit := True;
                        Exit_Index := Import_Count;
                     end if;
                     Functions (Item) := Import_Count;
                     Kinds (Item) := Imported;
                     Add_Import
                       (Name (First .. Name'Last),
                        Intern (Signature_Of (U, Item), Item));
                  else
                     raise Compiler_Defect with "unchecked wasm32 import";
                  end if;
               end;
            elsif Browser and then Kind_Of (U, Item) = Routine
              and then not (Has_Prepare and Has_Switch)
            then
               for V in Value_Id range 1 .. Value_Id (Value_Count (U, Item))
               loop
                  if Op_Of (U, Item, V) = Memory_Access then
                     case Memory_Operation (U, Item, V) is
                        when Landin.Memory.Stack_Prepare =>
                           Has_Prepare := True;
                        when Landin.Memory.Stack_Switch =>
                           Has_Switch := True;
                        when others => null;
                     end case;
                  end if;
               end loop;
            end if;
         end loop;
         if Command and then not Has_Exit then
            Exit_Index := Import_Count;
            Add_Import ("proc_exit", Void_Type (1));
         end if;
         if Has_Prepare then
            Prepare_Index := Import_Count;
            Add_Import ("prepare", Void_Type (2));
         end if;
         if Has_Switch then
            Switch_Index := Import_Count;
            Add_Import ("switch", Void_Type (2));
         end if;
      end Collect_Imports;

      --  Real functions let an address taken in IR use the ordinary
      --  indirect call path even for the two memory instructions.
      procedure Memory_Body (Kind : Routine_Kind);
      procedure Memory_Body (Kind : Routine_Kind) is
         B : Buffer;
      begin
         Put (B, 0);
         if Kind = Memory_Grow then
            Put (B, 16#20#);  --  local.get pages
            Put (B, 0);
            Put (B, 16#40#);
         else
            Put (B, 16#3F#);
         end if;
         Put (B, 0);  --  memory index
         Put (B, 16#0B#);
         Add_Function (Code, B);
      end Memory_Body;

      procedure Finish (Id : Octet);
      procedure Finish (Id : Octet) is
      begin
         Put (Binary, Id);
         Sized (Binary, Section);
         Section := Null_Unbounded_String;
      end Finish;

      procedure Limits (N : Natural);
      procedure Limits (N : Natural) is
      begin
         Put (Section, 1);
         Unsigned (Section, N);
         Unsigned (Section, N);
      end Limits;

      procedure I32_Const (B : in out Buffer; N : Bytes);
      procedure I32_Const (B : in out Buffer; N : Bytes) is
      begin
         Put (B, 16#41#);
         Signed_LEB (B, Bits (N), False);
      end I32_Const;

      procedure Offset_Expression (B : in out Buffer; N : Bytes);
      procedure Offset_Expression (B : in out Buffer; N : Bytes) is
      begin
         I32_Const (B, N);
         Put (B, 16#0B#);
      end Offset_Expression;

      procedure Global (Initial : Bytes; Mutable : Boolean := True);
      procedure Global (Initial : Bytes; Mutable : Boolean := True) is
      begin
         Put (Section, W32);
         Put (Section, Boolean'Pos (Mutable));
         Offset_Expression (Section, Initial);
      end Global;

      procedure Export (Name : String; Kind : Octet; Index : Natural);
      procedure Export (Name : String; Kind : Octet; Index : Natural) is
      begin
         Unsigned (Section, Name'Length);
         Append (Section, Name);
         Put (Section, Kind);
         Unsigned (Section, Index);
      end Export;

      procedure Mark (Id : Item_Id);
      procedure Mark (Id : Item_Id) is
      begin
         Slots (Id) := 1;
      end Mark;

      procedure Static_Data;
      procedure Static_Data is
         type Region is (Initialized, Zero, Thread_Local);
         Regions : array (Items) of Region := [others => Zero];
         Cursor : Bytes := Page;
         Payload : Buffer;
         Start : Bytes := 0;

         function Allocate (N : Bytes; Align : Targets.Byte_Alignment)
           return Bytes;
         function Allocate (N : Bytes; Align : Targets.Byte_Alignment)
           return Bytes
         is
            Base : constant Bytes := Targets.Align_Up (Cursor, Align);
         begin
            if Base > Maximum or else N > Maximum - Base then
               raise Image_Too_Large;
            end if;
            Cursor := Base + N;
            return Base;
         end Allocate;

         function Storage_Of (Item : Item_Id)
           return Targets.Layouts.Field_Extent;
         function Storage_Of (Item : Item_Id)
           return Targets.Layouts.Field_Extent
         is
            K : constant Type_Kind := Result_Of (U, Item);
         begin
            if K = Aggregate then
               declare
                  Plan : constant Targets.Layouts.Plan :=
                    Datum_Layout (U, Item, Facts);
               begin
                  return (Plan.Size, Plan.Alignment);
               end;
            elsif K = Fixed_Array then
               return Measure (Whole_Array_Shape (U, Item));
            end if;
            return (Bytes (Size (K)),
                    Targets.Alignment_Of (Facts, Size_Of (K, Facts)));
         end Storage_Of;

         --  Linear memory is zero on instantiation. Leave large gaps out
         --  of the binary and coalesce adjacent initializers.
         procedure Flush;
         procedure Flush is
         begin
            if Length (Payload) > 0 then
               Check_Decoder_Limit (Data_Segments, Segments + 1);
               if Browser then
                  Put (Data, 1);  --  passive segment
                  I32_Const (Copy_Segments, Start);
                  I32_Const (Copy_Segments, 0);
                  I32_Const (Copy_Segments, Bytes (Length (Payload)));
                  Put (Copy_Segments, 16#FC#);  --  memory.init
                  Put (Copy_Segments, 8);
                  Unsigned (Copy_Segments, Segments);
                  Put (Copy_Segments, 0);
                  Put (Copy_Segments, 16#FC#);  --  data.drop
                  Put (Copy_Segments, 9);
                  Unsigned (Copy_Segments, Segments);
               else
                  Put (Data, 0);
                  Offset_Expression (Data, Start);
               end if;
               Sized (Data, Payload);
               Segments := Segments + 1;
               Payload := Null_Unbounded_String;
            end if;
         end Flush;

         procedure Write (Pos : Bytes; Value : Bits; N : Positive := 4);
         procedure Write (Pos : Bytes; Value : Bits; N : Positive := 4) is
            Next : constant Bytes := Start + Bytes (Length (Payload));
         begin
            if Value = 0 then
               return;
            end if;
            if Pos < Next or else Pos > Next + 12 then
               Flush;
               Start := Pos;
            else
               Append (Payload,
                 String'(1 .. Natural (Pos - Next) => ASCII.NUL));
            end if;
            Little (Payload, Value, N);
         end Write;

         function Address (Target : Item_Id) return Bits
           is (if Target = No_Item then 0
               elsif Kind_Of (U, Target) = Routine
               then Bits (Slots (Target))
               else Bits (Addresses (Target)));

         procedure Slice_Data
           (Pos : Bytes; Target : Item_Id; First : Element_Total;
            Element : Field_Shape; Count : Bits);
         procedure Slice_Data
           (Pos : Bytes; Target : Item_Id; First : Element_Total;
            Element : Field_Shape; Count : Bits)
         is
            E : constant Targets.Layouts.Field_Extent := Measure (Element);
         begin
            Write (Pos, (if Target = No_Item then Bits (E.Alignment)
                         else Address (Target)
                           + Bits (First) * Bits (E.Size)));
            Write (Pos + 4, Count);
         end Slice_Data;

         --  Seed one element in the data section. Each memory.copy
         --  doubles the filled prefix, so even billion-element images
         --  need only logarithmic code. Nested seeds finish first.
         procedure Repeat (Base, Step, Copies : Bytes);
         procedure Repeat (Base, Step, Copies : Bytes) is
            Total : constant Bytes := Step * Copies;
            Filled : Bytes := Step;
            Count : Bytes;
         begin
            while Filled < Total loop
               Count := Bytes'Min (Filled, Total - Filled);
               I32_Const (Repeats, Base + Filled);
               I32_Const (Repeats, Base);
               I32_Const (Repeats, Count);
               Put (Repeats, 16#FC#);
               Put (Repeats, 10);
               Put (Repeats, 0);
               Put (Repeats, 0);
               Filled := Filled + Count;
            end loop;
         end Repeat;

         procedure Initialize (Item : Item_Id);
         procedure Initialize (Item : Item_Id) is
            Base : constant Bytes := Addresses (Item);
            K : constant Type_Kind := Result_Of (U, Item);

            procedure Field
              (Pos : Bytes; Shape : Field_Shape; Image : Aggregate_Field_Image;
               Value : Folded);
            procedure Record_Data
              (Pos : Bytes; Shape : Field_Shape;
               Parent : Aggregate_Field_Image;
               Top : Boolean := False);
            procedure Record_Data
              (Pos : Bytes; Shape : Field_Shape;
               Parent : Aggregate_Field_Image;
               Top : Boolean := False)
            is
               Plan : constant Targets.Layouts.Plan :=
                 (if Top then Datum_Layout (U, Item, Facts)
                  else Aggregate_Layout (U, Shape, Facts));
               Word : Bits := 0;
            begin
               for I in Plan.Offsets'Range loop
                  declare
                     Leaf : constant Field_Shape :=
                       (if Top then Nth_Field_Shape (U, Item, I)
                        else Nth_Aggregate_Field (U, Shape, I));
                     Child : constant Aggregate_Field_Image :=
                       (if Top then Field_Image_Of (U, Item, I)
                        else Descendant_Image_Of (U, Item, Parent, I));
                     Value : constant Folded :=
                       (if Top and then Leaf.Kind = Scalar_Field_Shape
                        then Nth_Field_Image (U, Item, I)
                        else Child.Value);
                  begin
                     if Leaf.Packing.Bits > 0 then
                        Word := Word or Packed_Field_Image
                          (U, Item, Leaf, Child, Value);
                     else
                        Field (Pos + Plan.Offsets (I), Leaf, Child, Value);
                     end if;
                  end;
               end loop;
               if Word /= 0 then
                  Write (Pos, Word, Positive (Plan.Size));
               end if;
            end Record_Data;

            procedure Field
              (Pos : Bytes; Shape : Field_Shape; Image : Aggregate_Field_Image;
               Value : Folded) is
            begin
               if Shape.Kind = Scalar_Field_Shape then
                  Write (Pos,
                    (if Image.Target /= No_Item then Address (Image.Target)
                     elsif Shape.Atoms /= No_Atom_Set then Bits
                       (Atom_Code (Atoms, Declaration_Id (Value)))
                     else Pattern (Value)), Size (Shape.Element));
               elsif Image.Slice then
                  Slice_Data (Pos, Image.Target, Image.Slice_First,
                              Image.Slice_Element, Bits (Value));
               elsif Image.Form = Absent then
                  null;
               elsif Shape.Kind = Aggregate_Field_Shape then
                  Record_Data (Pos, Shape, Image);
               elsif Shape.Kind = Variant_Field_Shape then
                  Write (Pos, Bits (Value - 1), Size (Shape.Element));
                  for I in 1 .. Image.Count loop
                     declare
                        Child : constant Aggregate_Field_Image :=
                          Descendant_Image_Of (U, Item, Image, I);
                     begin
                        Field (Pos + Variant_Payload_Field_Offset
                                 (U, Shape, Positive (Value), I, Facts, Cache),
                               Nth_Variant_Case_Field
                                 (U, Shape, Positive (Value), I),
                               Child, Child.Value);
                     end;
                  end loop;
               else
                  declare
                     Leaf : constant Field_Shape :=
                       Array_Element_Shape (U, Shape);
                     Step : constant Bytes := Measure (Leaf).Size;
                     Next : Bytes := Pos;
                  begin
                     if Image.Form = Element_Sequence then
                        for I in 1 .. Image.Count loop
                           declare
                              Child : constant Aggregate_Field_Image :=
                                Descendant_Image_Of (U, Item, Image, I);
                              Copies : constant Bytes :=
                                (if I = Image.Count then Bytes (Value) else 1);
                           begin
                              if not Is_Zero_Image (U, Item, Leaf, Child) then
                                 if Copies > 0 then
                                    Field (Next, Leaf, Child, Child.Value);
                                    Repeat (Next, Step, Copies);
                                 end if;
                              end if;
                              Next := Next + Step * Copies;
                           end;
                        end loop;
                     else
                        for I in 1 .. Image.Count loop
                           Write (Next, Pattern (Nth_Descriptor_Element
                             (U, Item, Image, Part_Position (I))),
                             Size (Shape.Element));
                           Next := Next + Step;
                        end loop;
                        if Image.Form in Repeated | Hybrid and Value /= 0 then
                           if Bytes (Shape.Length) > Bytes (Image.Count) then
                              Write (Next, Pattern (Value),
                                     Size (Leaf.Element));
                              Repeat (Next, Step, Bytes (Shape.Length)
                                      - Bytes (Image.Count));
                           end if;
                        end if;
                     end if;
                  end;
               end if;
            end Field;
         begin
            if Has_Slice_Image (U, Item) then
               Slice_Data (Base, Slice_Image_Source (U, Item),
                           Slice_Image_First (U, Item),
                           Slice_Image_Element (U, Item),
                           Bits (Slice_Image_Length (U, Item)));
            elsif K = Aggregate then
               Record_Data (Base, (others => <>), (others => <>), True);
            elsif Has_Recursive_Array_Image (U, Item) then
               declare
                  Root : constant Aggregate_Field_Image :=
                    Array_Image_Of (U, Item);
               begin
                  Field (Base, Whole_Array_Shape (U, Item), Root, Root.Value);
               end;
            elsif K = Fixed_Array then
               declare
                  N : constant Positive := Size (Array_Element (U, Item));
                  Prefix : constant Element_Total :=
                    (if Is_Repeated_Image (U, Item)
                     then Image_Prefix_Length (U, Item)
                     else Array_Length (U, Item));
                  Next : Bytes := Base;
               begin
                  for I in 1 .. Prefix loop
                     Write (Next, Pattern
                       (Nth_Image (U, Item, Part_Position (I))), N);
                     Next := Next + Bytes (N);
                  end loop;
                  if Is_Repeated_Image (U, Item)
                    and then Repeated_Image_Value (U, Item) /= 0
                  then
                     if Prefix < Array_Length (U, Item) then
                        Write (Next, Pattern
                          (Repeated_Image_Value (U, Item)), N);
                        Repeat (Next, Bytes (N),
                                Bytes (Array_Length (U, Item) - Prefix));
                     end if;
                  end if;
               end;
            elsif Signature_Of (U, Item) /= No_Signature then
               Write (Base, Address (Function_Target (U, Item)));
            elsif Address_Target (U, Item) /= No_Item then
               Write (Base, Address (Address_Target (U, Item)));
            else
               Write (Base, Pattern (Images.Folded (U, Item)), Size (K));
            end if;
         end Initialize;

         procedure Write_Evidence (Id : Evidence_Id);
         procedure Write_Evidence (Id : Evidence_Id) is
            E : constant Targets.Layouts.Field_Extent :=
              Measure (Evidence_Represented (U, Id));
            Pos : Bytes := Evidence (Id);
         begin
            Write (Pos, Bits (E.Size));
            Write (Pos + 4, Bits (E.Alignment));
            Pos := Pos + 8;
            for I in 1 .. Evidence_Entry_Count (U, Id) loop
               if Is_Kept (Kept, Id, I) then
                  Write (Pos, Address (Evidence_Entry_Target (U, Id, I)));
               end if;
               Pos := Pos + 4;
            end loop;
            for I in 1 .. Evidence_Parent_Count (U, Id) loop
               Write (Pos, Bits (Evidence
                 (Evidence_Parent_Target (U, Id, I))));
               Pos := Pos + 4;
            end loop;
         end Write_Evidence;
      begin
         for Item in Items loop
            if Kind_Of (U, Item) = Datum then
               if Is_Thread_Storage (U, Item) then
                  Regions (Item) := Thread_Local;
               elsif (if Result_Of (U, Item) in Fixed_Array | Aggregate
                      then Has_Image (U, Item)
                        or else Has_Slice_Image (U, Item)
                      else Signature_Of (U, Item) /= No_Signature
                        or else Address_Target (U, Item) /= No_Item
                        or else Images.Folded (U, Item) /= 0)
               then
                  Regions (Item) := Initialized;
               end if;
            end if;
         end loop;
         for Id in Tables loop
            if Id > Tables'First
              and then Shares_Evidence_Table (U, Id - 1, Id)
            then
               Evidence (Id) := Evidence (Id - 1);
            else
               Evidence (Id) := Allocate (Targets.Evidence_Table_Size
                 (Facts, Evidence_Entry_Count (U, Id)
                    + Evidence_Parent_Count (U, Id)), 4);
            end if;
         end loop;
         for Part in Region loop
            Cursor := Targets.Align_Up (Cursor, 16);
            if Part = Thread_Local then
               TLS_Base := Cursor;
            end if;
            for Item in Items loop
               if Kind_Of (U, Item) = Datum and then Regions (Item) = Part then
                  declare
                     E : constant Targets.Layouts.Field_Extent :=
                       Storage_Of (Item);
                  begin
                     Addresses (Item) := Allocate (E.Size, E.Alignment);
                  end;
               end if;
            end loop;
         end loop;
         Stack_Limit := Targets.Align_Up (Cursor, 16) + Panic_Size;
         Heap_Base := Stack_Limit + Stack_Size;
         if Heap_Base > Maximum then
            raise Image_Too_Large;
         end if;
         for Id in Tables loop
            if Id = Tables'First or else Evidence (Id) /= Evidence (Id - 1)
            then
               Write_Evidence (Id);
            end if;
         end loop;
         for Item in Items loop
            if Regions (Item) = Initialized then
               Initialize (Item);
            end if;
         end loop;
         Flush;
      end Static_Data;

      procedure Routine_Body (Item : Item_Id);
      procedure Routine_Body (Item : Item_Id) is
         Sig : constant Signature_Id := Signature_Of (U, Item);
         Errors : constant Atom_Set_Id := Signature_Errors (U, Sig);
         Layout : constant Frame := Frame_Of (U, Item);
         Frame_Size : constant Bytes := Extent (Layout) + 16;
         Parameters : constant Natural := Parameter_Count (U, Item);
         FP : constant Natural := Parameters + Extra (Sig);
         PC : constant Natural := FP + 1;
         Scratch : constant Natural := FP + 2;
         Temp : constant Natural := FP + 3;
         Wide_Temp : constant Natural := FP + 4;
         High : constant Natural := FP + 5;
         First : constant Natural := FP + 6;
         Blocks : constant Natural := Block_Count (U, Item);

         --  A forward edge can branch straight to the end of a block.
         --  Avoid a loop with thousands of predecessors and a dispatch
         --  table with thousands of successors for a large cleanup tree.
         function Needs_Dispatch return Boolean;
         function Needs_Dispatch return Boolean is
         begin
            for I in Block_Id range 1 .. Block_Id (Blocks) loop
               declare
                  Last : constant Value_Id :=
                    Nth_Value (U, Item, I, Length (U, Item, I));
                  Action : constant Opcode := Op_Of (U, Item, Last);
               begin
                  if (Action in Jump | Branch
                      and then Target_Of (U, Item, Last) <= I)
                    or else (Action = Branch
                             and then Alternative_Of (U, Item, Last) <= I)
                  then
                     return True;
                  end if;
               end;
            end loop;
            return False;
         end Needs_Dispatch;

         Dispatch : constant Boolean := Needs_Dispatch;
         Statistics : Landin.Build_Reports.Routine_Statistics :=
           (Item => Item, Frame_Bytes => Frame_Size,
            Stack_Bytes => Frame_Size, others => <>);
         B : Buffer;
         V : Value_Id := IR.No_Value;
         Depth : Natural := 0;
         function K (Id : Value_Id) return Type_Kind
           is (Result_Of (U, Item, Id));
         function Operand (I : Positive) return Value_Id
           is (Nth_Operand (U, Item, V, I));

         subtype Value_Type is Octet range Double .. W32;
         Ranks : Value_Maps.Buffer (Value_Count (U, Item));
         Bases : array (Value_Type) of Natural;
         function Local (Id : Value_Id) return Natural
           is (Bases (Carrier (K (Id))) + Ranks.Data (Positive (Id)) - 1);

         --  Verified values live within one block. Walk it backwards,
         --  claiming a typed local at the last use and releasing it at
         --  the definition. Keep the result distinct from every operand
         --  through that instruction: an atomic update saves the old
         --  value before reading the address and input again.
         procedure Allocate_Locals;
         procedure Allocate_Locals is
            Free : array (Value_Type) of Code_Vectors.Vector;
            Counts : array (Value_Type) of Natural := [others => 0];
            Total : Natural := First;
            Groups : Natural := 2;

            procedure Claim (Id : Value_Id);
            procedure Claim (Id : Value_Id) is
               Rank : Natural renames Ranks.Data (Positive (Id));
               T : constant Value_Type := Carrier (K (Id));
            begin
               if Rank /= 0 then
                  return;
               elsif not Free (T).Is_Empty then
                  Rank := Free (T).Last_Element;
                  Free (T).Delete_Last;
               else
                  if Total >= Max_Locals then
                     raise Routine_Too_Large with
                       "wasm32 supports at most" & Max_Locals'Image
                       & " locals including parameters and scratch space"
                       & Context (Item) & ". Split the routine";
                  end if;
                  Total := Total + 1;
                  if Counts (T) = 0 then
                     Groups := Groups + 1;
                  end if;
                  Counts (T) := Counts (T) + 1;
                  Rank := Counts (T);
               end if;
            end Claim;
         begin
            for I in 1 .. Blocks loop
               for J in reverse 1 .. Length (U, Item, Block_Id (I)) loop
                  declare
                     Id : constant Value_Id :=
                       Nth_Value (U, Item, Block_Id (I), J);
                  begin
                     for P in 1 .. Operand_Count (U, Item, Id) loop
                        Claim (Nth_Operand (U, Item, Id, P));
                     end loop;
                     if Op_Of (U, Item, Id) = Evidence_Self then
                        --  This projection also reads the receiver.
                        Claim (Nth_Operand
                          (U, Item, Nth_Operand (U, Item, Id, 1), 1));
                     end if;
                     if K (Id) in Scalar_Name then
                        --  Even a discarded result can be read by a
                        --  check or a store within its own instruction.
                        Claim (Id);
                        Free (Carrier (K (Id))).Append
                          (Ranks.Data (Positive (Id)));
                     end if;
                  end;
               end loop;
            end loop;

            Unsigned (B, Groups);
            Unsigned (B, 4);
            Put (B, W32);
            Unsigned (B, 2);
            Put (B, W64);
            Total := First;
            for T in Value_Type loop
               Bases (T) := Total;
               if Counts (T) > 0 then
                  Unsigned (B, Counts (T));
                  Put (B, T);
                  Total := Total + Counts (T);
               end if;
            end loop;
         end Allocate_Locals;

         procedure Op (Byte : Octet);
         procedure Op (Byte : Octet) is
         begin
            Put (B, Byte);
            Statistics.Instructions := Statistics.Instructions + 1;
         end Op;

         procedure Indexed (Byte : Octet; Index : Natural);
         procedure Indexed (Byte : Octet; Index : Natural) is
         begin
            Op (Byte);
            Unsigned (B, Index);
         end Indexed;

         procedure Get (Index : Natural);
         procedure Get (Index : Natural) is
         begin
            Indexed (16#20#, Index);
         end Get;

         procedure Save (Index : Natural);
         procedure Save (Index : Natural) is
         begin
            Indexed (16#21#, Index);
         end Save;

         procedure Arg (I : Positive);
         procedure Arg (I : Positive) is
         begin
            Get (Local (Operand (I)));
         end Arg;

         procedure Const (N : Bits; Wide : Boolean := False);
         procedure Const (N : Bits; Wide : Boolean := False) is
         begin
            Op (if Wide then 16#42# else 16#41#);
            Signed_LEB (B, N, Wide);
         end Const;

         procedure Plus (Offset : Bytes);
         procedure Plus (Offset : Bytes) is
         begin
            if Offset /= 0 then
               Const (Bits (Offset));
               Op (16#6A#);
            end if;
         end Plus;

         procedure Slot_Address (Slot : Slot_Id);
         procedure Slot_Address (Slot : Slot_Id) is
         begin
            Get (FP);
            Const (Bits (Slot_Offset (Layout, Slot)));
            Op (16#6B#);
         end Slot_Address;

         procedure Datum_Address (Id : Item_Id);
         procedure Datum_Address (Id : Item_Id) is
         begin
            if Is_Thread_Storage (U, Id) then
               Indexed (16#23#, TLS);
               Plus (Addresses (Id) - TLS_Base);
            else
               Const (Bits (Addresses (Id)));
            end if;
         end Datum_Address;

         procedure Normalize (Kind : Type_Kind);
         procedure Normalize (Kind : Type_Kind) is
         begin
            case Kind is
               when I8 => Op (16#C0#);
               when I16 => Op (16#C1#);
               when U8 | U16 =>
                  Const (if Kind = U8 then 255 else 65_535);
                  Op (16#71#);
               when Bool =>
                  Op (16#45#);
                  Op (16#45#);
               when others => null;
            end case;
         end Normalize;

         procedure Access_Cell (Kind : Scalar_Name; Writing : Boolean);
         procedure Access_Cell (Kind : Scalar_Name; Writing : Boolean) is
            N : constant Positive := Size (Kind);
         begin
            if Writing then
               Op (case Kind is
                      when Bool | U8 | I8 => 16#3A#,
                      when U16 | I16 => 16#3B#,
                      when U64 | I64 => 16#37#,
                      when F32 => 16#38#,
                      when F64 => 16#39#,
                      when others => 16#36#);
            else
               Op (case Kind is
                      when Bool | U8 => 16#2D#,
                      when I8 => 16#2C#,
                      when U16 => 16#2F#,
                      when I16 => 16#2E#,
                      when U64 | I64 => 16#29#,
                      when F32 => 16#2A#,
                      when F64 => 16#2B#,
                      when others => 16#28#);
            end if;
            Put (B, (if N = 8 then 3 elsif N = 4 then 2
                     elsif N = 2 then 1 else 0));
            Put (B, 0);
            if not Writing and Kind = Bool then
               Normalize (Bool);
            end if;
         end Access_Cell;

         procedure Read_Slot (Slot : Slot_Id);
         procedure Read_Slot (Slot : Slot_Id) is
         begin
            Slot_Address (Slot);
            Access_Cell (Type_Of (U, Item, Slot), False);
            Statistics.Stack_Loads := Statistics.Stack_Loads + 1;
         end Read_Slot;

         procedure Transfer (Count : Bytes; Clear : Boolean := False);
         procedure Transfer (Count : Bytes; Clear : Boolean := False) is
         begin
            if Clear then
               Const (0);
            end if;
            Const (Bits (Count));
            Indexed (16#FC#, (if Clear then 11 else 10));
            Put (B, 0);
            if not Clear then
               Put (B, 0);
            end if;
         end Transfer;

         procedure Trap (Reason : Panics.Kind);
         procedure Trap (Reason : Panics.Kind) is
         begin
            if Handler /= No_Item then
               --  A second panic terminates immediately. Switch to the
               --  reserved reporting stack before calling user code.
               Indexed (16#23#, Active);
               Op (16#45#);
               Indexed (4, Empty);
               Const (1);
               Indexed (16#24#, Active);
               if Browser then
                  --  TLS follows this Worker through every stack switch.
                  --  Leave one aligned cell above the panic SP so the
                  --  topmost memory32 page is usable too.
                  Indexed (16#23#, TLS);
                  Plus (Stack_Limit - TLS_Base - 16);
               else
                  Const (Bits (Stack_Limit));
               end if;
               Indexed (16#24#, SP);
               if Browser then
                  Indexed (16#23#, TLS);
                  Plus (Stack_Limit - Panic_Size - TLS_Base);
               else
                  Const (Bits (Stack_Limit - Panic_Size));
               end if;
               Indexed (16#24#, Limit);
               Const (Bits (Panics.Code (Panic.all, Reason)));
               Const (Bits (Panics.Site
                 (Panic.all, (if V = IR.No_Value then Origin_Of (U, Item)
                              else Origin_Of (U, Item, V)), Reason)));
               Indexed (16#10#, Functions (Handler));
               Op (16#0B#);
            end if;
            Op (0);
         end Trap;

         procedure Check (Reason : Panics.Kind);
         procedure Check (Reason : Panics.Kind) is
         begin
            Indexed (4, Empty);
            Trap (Reason);
            Op (16#0B#);
         end Check;

         procedure Guard;
         procedure Guard is
         begin
            Check (Panics.For_Value (U, Item, V));
         end Guard;

         function Slot_Size (Slot : Slot_Id) return Bytes;
         function Slot_Size (Slot : Slot_Id) return Bytes is
            N : Bytes;
            A : Targets.Byte_Alignment;
         begin
            Aggregate_Extent (U, Item, Slot, Facts, N, A);
            return N;
         end Slot_Size;

         procedure Prologue;
         procedure Prologue is
         begin
            --  SP >= limit on every entry, hence subtraction cannot wrap.
            Indexed (16#23#, SP);
            Indexed (16#22#, FP);
            Indexed (16#23#, Limit);
            Op (16#6B#);
            Const (Bits (Frame_Size));
            Op (16#49#);
            Check (Panics.Stack_Exhausted);
            Get (FP);
            Const (Bits (Frame_Size));
            Op (16#6B#);
            Indexed (16#24#, SP);
            for I in 1 .. Parameters loop
               declare
                  Slot : constant Slot_Id := Nth_Parameter (U, Item, I);
                  Home : constant Slot_Id := In_Place_Home (U, Item, Slot);
                  Index : constant Natural := Extra (Sig) + I - 1;
               begin
                  if Is_Aggregate (U, Item, Slot)
                    or else Is_Array (U, Item, Slot)
                  then
                     Get (Index);
                     Indexed (4, Empty);
                     Slot_Address (Slot);
                     Get (Index);
                     Transfer (Slot_Size (Slot));
                     Op (5);
                     Slot_Address (Slot);
                     Transfer (Slot_Size (Slot), Clear => True);
                     Op (16#0B#);
                  else
                     if Home /= No_Slot then
                        Get (Index);
                        Op (16#45#);
                        Indexed (4, Empty);
                        Slot_Address (Home);
                        Transfer (Slot_Size (Home), Clear => True);
                        Slot_Address (Home);
                        Save (Index);
                        Op (16#0B#);
                     end if;
                     Slot_Address (Slot);
                     Get (Index);
                     Access_Cell (Type_Of (U, Item, Slot), True);
                  end if;
               end;
            end loop;
         end Prologue;

         procedure Real_Const (Kind : Float_Name; N : Bits);
         procedure Real_Const (Kind : Float_Name; N : Bits) is
         begin
            Op (if Kind = F32 then 16#43# else 16#44#);
            Little (B, N, Size (Kind));
         end Real_Const;

         procedure Convert;
         procedure Convert is
            From : constant Scalar_Name := K (Operand (1));
            Into : constant Scalar_Name := K (V);
            Wide : constant Boolean := Carrier (From) = W64;
            To_Wide : constant Boolean := Carrier (Into) = W64;
            Source_Double : constant Boolean := From = F64;

            procedure Float_Bound (Value : Folded);
            procedure Float_Bound (Value : Folded) is
            begin
               Arg (1);
               Op (if Source_Double then 16#9D# else 16#8F#); -- trunc
               Real_Const
                 (From, Bits (Convert_Integer_To_Float (Value, From)));
            end Float_Bound;
         begin
            if From in Float_Name and then Into in Float_Name then
               Arg (1);
               if From = F32 and Into = F64 then
                  Op (16#BB#);
               elsif From = F64 and Into = F32 then
                  --  A finite double that rounds to infinity overflows.
                  --  Infinities and NaNs themselves remain representable.
                  Op (16#B6#);
                  Indexed (16#22#, Local (V));
                  Op (16#8B#);
                  Real_Const (F32, 16#7F80_0000#);
                  Op (16#5B#);
                  Arg (1);
                  Op (16#99#);
                  Real_Const (F64, 16#7FF0_0000_0000_0000#);
                  Op (16#63#);
                  Op (16#71#);
                  Guard;
                  Get (Local (V));
               end if;
            elsif Into in Float_Name then
               Arg (1);
               Op ((if Into = F32 then 16#B2# else 16#B7#)
                   + (if Wide then 2 else 0)
                     + Boolean'Pos (not Signed (From)));
            elsif From in Float_Name and Into = Bool then
               Arg (1);
               Real_Const (From, 0);
               Op (if Source_Double then 16#62# else 16#5C#);
               Indexed (16#22#, Local (V));
               Arg (1);
               Real_Const (From, Bits (Convert_Bool_To_Float (1, From)));
               Op (if Source_Double then 16#62# else 16#5C#);
               Op (16#71#);
               Guard;
               Get (Local (V));
            elsif From in Float_Name then
               --  Check the truncated whole part against powers of two.
               --  Ordered comparisons also reject NaN. Use 2^63 * 2 for
               --  the unsigned 64-bit bound outside Folded's domain.
               Float_Bound (Lowest (Into, Facts));
               Op (if Source_Double then 16#66# else 16#60#);
               if Into = U64 then
                  Arg (1);
                  Real_Const
                    (From, (if Source_Double then 16#43F0_0000_0000_0000#
                                     else 16#5F80_0000#));
               else
                  Float_Bound (Highest (Into, Facts) + 1);
               end if;
               Op (if Source_Double then 16#63# else 16#5D#);
               Op (16#71#);
               Op (16#45#);
               Guard;
               Arg (1);
               Op ((if To_Wide then 16#AE# else 16#A8#)
                   + (if Source_Double then 2 else 0)
                   + Boolean'Pos (not Signed (Into)));
            else
               if Into = Bool then
                  Arg (1);
                  Const (1, Wide);
                  Op (if Wide then 16#56# else 16#4B#);
                  Guard;
               elsif From /= Bool and then not Is_Unchecked (U, Item, V) then
                  if Lowest (Into, Facts) > Lowest (From, Facts) then
                     Arg (1);
                     Const (Pattern (Lowest (Into, Facts)), Wide);
                     Op (if Wide then 16#53# else 16#48#);
                     Guard;
                  end if;
                  if Highest (Into, Facts) < Highest (From, Facts) then
                     Arg (1);
                     Const (Bits (Highest (Into, Facts)), Wide);
                     Op ((if Wide then 16#55# else 16#4A#)
                         + Boolean'Pos (not Signed (From)));
                     Guard;
                  end if;
               end if;
               Arg (1);
               if Wide and not To_Wide then
                  Op (16#A7#);
               elsif To_Wide and not Wide then
                  Op (if Signed (From) then 16#AC# else 16#AD#);
               end if;
            end if;
         end Convert;

         --  High half of a 64 by 64 product in radix 2**32. Accumulate
         --  the two cross products separately so neither carry is lost.
         procedure Product_High;
         procedure Product_High is
            procedure Half (Index : Positive; Upper : Boolean);
            procedure Half (Index : Positive; Upper : Boolean) is
            begin
               Arg (Index);
               if Upper then
                  Const (32, True);
                  Op (16#88#);
               else
                  Const (16#FFFF_FFFF#, True);
                  Op (16#83#);
               end if;
            end Half;
         begin
            Half (1, False);
            Half (2, False);
            Op (16#7E#);
            Const (32, True);
            Op (16#88#);
            Half (1, True);
            Half (2, False);
            Op (16#7E#);
            Op (16#7C#);
            Indexed (16#22#, High);
            Const (32, True);
            Op (16#88#);
            Get (High);
            Const (16#FFFF_FFFF#, True);
            Op (16#83#);
            Half (1, False);
            Half (2, True);
            Op (16#7E#);
            Op (16#7C#);
            Const (32, True);
            Op (16#88#);
            Op (16#7C#);
            Half (1, True);
            Half (2, True);
            Op (16#7E#);
            Op (16#7C#);
         end Product_High;

         procedure Binary_Op (Action : Binary_Kind);
         procedure Binary_Op (Action : Binary_Kind) is
            Kind : constant Scalar_Name := K (Operand (1));
            Wide : constant Boolean := Carrier (Kind) = W64;
            Sign : constant Boolean := Signed (Kind);
            Shift : constant Natural := (if Wide then 18 else 0);
            Uns : constant Natural := Boolean'Pos (not Sign);
            Width : constant Positive := 8 * Size (Kind);
            Checked : constant Boolean :=
              Action in Add | Subtract | Multiply
              and then not Is_Unchecked (U, Item, V);

            procedure Pair;
            procedure Pair is
            begin
               Arg (1);
               Arg (2);
            end Pair;
         begin
            if Kind in Float_Name then
               Pair;
               if Action in Comparison_Kind then
                  Op ((if Kind = F32 then 16#5B# else 16#61#)
                      + (case Action is
                            when Equal_To => 0, when Not_Equal_To => 1,
                            when Less_Than => 2, when Greater_Than => 3,
                            when Less_Or_Equal => 4, when others => 5));
               else
                  Op ((if Kind = F32 then 16#92# else 16#A0#)
                      + (case Action is
                            when Add => 0, when Subtract => 1,
                            when Multiply => 2, when others => 3));
               end if;
            elsif Action in Comparison_Kind then
               Pair;
               Op ((if Wide then 16#51# else 16#46#)
                   + (case Action is
                         when Equal_To => 0, when Not_Equal_To => 1,
                         when Less_Than => 2 + Uns,
                         when Greater_Than => 4 + Uns,
                         when Less_Or_Equal => 6 + Uns,
                         when others => 8 + Uns));
            elsif Action in Divide | Remainder then
               Arg (2);
               Op (if Wide then 16#50# else 16#45#);
               Guard;
               if Sign and Action = Divide then
                  Arg (1);
                  Const (Pattern (Lowest (Kind, Facts)), Wide);
                  Op (if Wide then 16#51# else 16#46#);
                  Arg (2);
                  Const (Bits'Last, Wide);
                  Op (if Wide then 16#51# else 16#46#);
                  Op (16#71#);
                  Guard;
               end if;
               Pair;
               Op ((if Action = Divide then 16#6D# else 16#6F#)
                   + Shift + Uns);
            elsif Action in Shift_Left | Shift_Right then
               if Sign then
                  Arg (2);
                  Const (0, Wide);
                  Op (if Wide then 16#53# else 16#48#);
                  Guard;
               end if;
               Pair;
               Op ((if Action = Shift_Left then 16#74# else 16#75# + Uns)
                   + Shift);
               Const (0, Wide);
               Arg (2);
               Const (Bits (Width), Wide);
               Op (if Wide then 16#54# else 16#49#);
               Op (16#1B#);
            elsif Action = Rotate_Left and Width < 32 then
               Pair;
               Op (16#74#);
               Arg (1);
               Const (Bits (Width));
               Arg (2);
               Op (16#6B#);
               Op (16#76#);
               Op (16#72#);
            elsif Action = Multiply_High then
               Product_High;
            elsif Checked and not Wide then
               --  The full product of two 32-bit operands fits i64,
               --  including the unsigned case.
               for I in 1 .. 2 loop
                  Arg (I);
                  Op (16#AC# + Uns);
               end loop;
               Op (if Action = Add then 16#7C#
                   elsif Action = Subtract then 16#7D# else 16#7E#);
               Indexed (16#22#, Wide_Temp);
               Const (Bits (Highest (Kind, Facts)), True);
               Op (16#55# + Uns);
               Guard;
               if Sign then
                  Get (Wide_Temp);
                  Const (Pattern (Lowest (Kind, Facts)), True);
                  Op (16#53#);
                  Guard;
               end if;
               Get (Wide_Temp);
               Op (16#A7#);
            else
               Pair;
               Op (Shift + (case Action is
                      when Add | Wrapping_Add => 16#6A#,
                      when Subtract | Wrapping_Subtract => 16#6B#,
                      when Multiply | Wrapping_Multiply => 16#6C#,
                      when Bitwise_And => 16#71#,
                      when Bitwise_Or => 16#72#,
                      when Bitwise_Xor => 16#73#,
                      when Rotate_Left => 16#77#,
                      when others => raise Compiler_Defect));
               if Checked then
                  Save (Wide_Temp);
                  if Action = Multiply then
                     Product_High;
                     if Sign then
                        --  Convert high half to a signed product and
                        --  compare with sign extension of the low half.
                        for I in 1 .. 2 loop
                           Arg (I);
                           Const (63, True);
                           Op (16#87#);
                           Arg (3 - I);
                           Op (16#83#);
                           Op (16#7D#);
                        end loop;
                        Get (Wide_Temp);
                        Const (63, True);
                        Op (16#87#);
                     else
                        Const (0, True);
                     end if;
                     Op (16#52#);
                  elsif Sign then
                     Arg (1);
                     Get (Wide_Temp);
                     Op (16#85#);
                     Arg (2);
                     if Action = Add then
                        Get (Wide_Temp);
                     else
                        Arg (1);
                     end if;
                     Op (16#85#);
                     Op (16#83#);
                     Const (0, True);
                     Op (16#53#);
                  else
                     Get (Wide_Temp);
                     Arg (1);
                     Op (if Action = Add then 16#54# else 16#56#);
                  end if;
                  Guard;
                  Get (Wide_Temp);
               end if;
            end if;
         end Binary_Op;

         type Location is record
            Base : Storage;
            Offset : Bytes := 0;
            Shape : Field_Shape;
            Count : Bytes := 0;
         end record;

         function Locate
           (Base : Storage; Field : Element_Total; Path : Path_Step_Array;
            Which, Payload_Field : Natural := 0) return Location;
         function Locate
           (Base : Storage; Field : Element_Total; Path : Path_Step_Array;
            Which, Payload_Field : Natural := 0) return Location
         is
            L : Location := (Base => Base, others => <>);
            Whole_Array : Boolean := False;
         begin
            case Base.Kind is
               when Runtime_Address =>
                  L.Shape := Address_Shape (U, Item, Base.Address);
                  if Field > 0 then
                     declare
                        Step : constant Path_Step_Array :=
                          [1 => (Part_Position (Field), 0)];
                     begin
                        L.Offset := Path_Offset
                          (U, L.Shape, Step, Facts, Cache);
                        L.Shape := Shape_At (U, L.Shape, Step);
                     end;
                  end if;
               when Module_Datum =>
                  if Result_Of (U, Base.Datum) = Fixed_Array then
                     L.Shape := Whole_Array_Shape (U, Base.Datum);
                     Whole_Array := True;
                  elsif Field > 0 then
                     L.Offset := Datum_Layout (U, Base.Datum, Facts)
                       .Offsets (Positive (Field));
                     L.Shape := Nth_Field_Shape
                       (U, Base.Datum, Positive (Field));
                  else
                     if Result_Of (U, Base.Datum) = Aggregate then
                        L.Count := Datum_Layout (U, Base.Datum, Facts).Size;
                     end if;
                     return L;
                  end if;
               when Frame_Slot =>
                  if Is_Array (U, Item, Base.Slot) then
                     L.Shape := Whole_Slot_Array_Shape (U, Item, Base.Slot);
                     Whole_Array := True;
                  elsif Field > 0 then
                     L.Offset := Slot_Offset (Layout, Base.Slot)
                       - Field_Offset (U, Item, Layout, Base.Slot,
                                       Part_Position (Field), Facts);
                     L.Shape := Nth_Slot_Field_Shape
                       (U, Item, Base.Slot, Positive (Field));
                  else
                     if Is_Aggregate (U, Item, Base.Slot) then
                        L.Count := Slot_Size (Base.Slot);
                     end if;
                     return L;
                  end if;
            end case;
            if Whole_Array and Field > 0 then
               L.Shape := Array_Element_Shape (U, L.Shape);
               L.Offset := Bytes (Field - 1) * Measure (L.Shape).Size;
            end if;
            L.Offset := L.Offset + Path_Offset
              (U, L.Shape, Path, Facts, Cache);
            L.Shape := Shape_At (U, L.Shape, Path);
            if Payload_Field /= 0 then
               L.Offset := L.Offset + Variant_Payload_Field_Offset
                 (U, L.Shape, Which, Payload_Field, Facts, Cache);
               L.Shape := Nth_Variant_Case_Field
                 (U, L.Shape, Which, Payload_Field);
            end if;
            L.Count := Measure (L.Shape).Size;
            return L;
         end Locate;

         procedure Address (L : Location);
         procedure Address (L : Location) is
         begin
            case L.Base.Kind is
               when Module_Datum => Datum_Address (L.Base.Datum);
               when Frame_Slot => Slot_Address (L.Base.Slot);
               when Runtime_Address => Read_Slot (L.Base.Address);
            end case;
            Plus (L.Offset);
         end Address;

         procedure Packed_Access
           (Shape : Field_Shape; Element, Writing : Boolean);
         procedure Packed_Access
           (Shape : Field_Shape; Element, Writing : Boolean)
         is
            Geometry : constant Landin.Packed.Geometry := Shape.Packing;
            Storage_Type : constant Scalar_Name :=
              (case Targets.Packed.Carrier (Geometry.Storage) is
                  when Targets.Byte_1 => U8, when Targets.Byte_2 => U16,
                  when Targets.Byte_4 => U32, when others => U64);
            Mask : constant Bits := Landin.Packed.Mask (Geometry.Bits);
            Set_Id : constant Atom_Set_Id :=
              (if Element then Array_Element_Shape (U, Shape).Atoms
               else Shape.Atoms);
            Input : constant Positive := (if Element then 2 else 1);

            procedure Recode;
            procedure Recode is
            begin
               if Set_Id = No_Atom_Set then
                  return;
               end if;
               Save (High);
               Indexed (2, W64);
               for I in 1 .. Atom_Count (U, Set_Id) loop
                  declare
                     Code : constant Bits :=
                       Bits (Atom_Code (Atoms, Nth_Atom (U, Set_Id, I)));
                     Raw : constant Bits := Nth_Encoding (U, Set_Id, I);
                  begin
                     Const ((if Writing then Raw else Code), True);
                     Get (High);
                     Const ((if Writing then Code else Raw), True);
                     Op (16#51#);
                     Indexed (16#0D#, 0);
                     Op (16#1A#);
                  end;
               end loop;
               Trap (Panics.Bad_Conversion);
               Op (16#0B#);
            end Recode;
         begin
            Save (Scratch);
            if Element then
               Arg (1);
               Const (Bits (Geometry.Bits));
               Op (16#6C#);
               Plus (Bytes (Geometry.First));
            else
               Const (Bits (Geometry.First));
            end if;
            Op (16#AD#);
            Save (Wide_Temp);
            if Writing then
               Get (Scratch);
            end if;
            Get (Scratch);
            Access_Cell (Storage_Type, False);
            if Storage_Type /= U64 then
               Op (16#AD#);
            end if;
            if Writing then
               Const (Mask, True);
               Get (Wide_Temp);
               Op (16#86#);
               Const (Bits'Last, True);
               Op (16#85#);
               Op (16#83#);
               Arg (Input);
               if Carrier (K (Operand (Input))) /= W64 then
                  Op (16#AD#);
               end if;
               Recode;
               Indexed (16#22#, High);
               Const (Mask, True);
               Op (16#56#);
               Check (Panics.Bad_Conversion);
               Get (High);
               Get (Wide_Temp);
               Op (16#86#);
               Op (16#84#);
               if Storage_Type /= U64 then
                  Op (16#A7#);
               end if;
               Access_Cell (Storage_Type, True);
            else
               Get (Wide_Temp);
               Op (16#88#);
               Const (Mask, True);
               Op (16#83#);
               Recode;
               if Carrier (K (V)) /= W64 then
                  Op (16#A7#);
               end if;
            end if;
         end Packed_Access;

         procedure Storage_Op (Action : Opcode);
         procedure Storage_Op (Action : Opcode) is
            function Base return Storage is
              (case Action is
                  when Load_Field | Store_Field
                    | Load_Element | Store_Element =>
                    (if not Reaches_A_Slot (U, Item, V)
                     then (Module_Datum, Datum_Of (U, Item, V))
                     elsif Is_Address (U, Item, Slot_Of (U, Item, V))
                     then (Runtime_Address, Slot_Of (U, Item, V))
                     else (Frame_Slot, Slot_Of (U, Item, V))),
                  when Load_Variant_Tag | Load_Variant_Field =>
                    Source_Of (U, Item, V),
                  when others => Destination_Of (U, Item, V));
            Field : constant Element_Total :=
              (if Action in Load_Field | Store_Field
               then Element_Total (Field_Of (U, Item, V))
               else Element_Total (Element_Field_Of (U, Item, V)));
            Payload : constant Boolean :=
              Action in Load_Variant_Field | Store_Variant_Field
                      | Load_Element | Store_Element | Copy_Array | Fill_Array;
            L : constant Location := Locate
              (Base, Field, Path_Of (U, Item, V),
               (if Payload then Variant_Case_Of (U, Item, V) else 0),
               (if Payload then Variant_Payload_Field_Of (U, Item, V) else 0));
            Writing : constant Boolean :=
              Action in Store_Field | Store_Element | Store_Variant_Field;
            Is_Index : constant Boolean :=
              Action in Load_Element | Store_Element
              or else (Action = Storage_Address
                       and then Storage_Address_Has_Index (U, Item, V));
         begin
            Address (L);
            if Is_Index then
               --  A packed index selects bits in a carrier. Even in
               --  unchecked code it must not wrap the shift count.
               if L.Shape.Packing.Bits > 0
                 or else not Is_Unchecked (U, Item, V)
               then
                  Arg (1);
                  Const (Bits (L.Shape.Length));
                  Op (16#4F#);
                  Guard;
               end if;
               if L.Shape.Packing.Bits > 0 then
                  Packed_Access (L.Shape, True, Writing);
                  return;
               end if;
               declare
                  Leaf : constant Field_Shape :=
                    Array_Element_Shape (U, L.Shape);
               begin
                  Arg (1);
                  Const (Bits (Measure (Leaf).Size));
                  Op (16#6C#);
                  Op (16#6A#);
                  if Action /= Storage_Address then
                     Plus (Path_Offset (U, Leaf, Element_Path_Of (U, Item, V),
                                        Facts, Cache));
                  end if;
               end;
            elsif L.Shape.Packing.Bits > 0
              and then Action in Load_Field | Store_Field
            then
               Packed_Access (L.Shape, False, Writing);
               return;
            end if;
            case Action is
               when Place_Address | Storage_Address => null;
               when Load_Field | Load_Element | Load_Variant_Tag
                  | Load_Variant_Field =>
                  Access_Cell (K (V), False);
               when Store_Field | Store_Element | Store_Variant_Field =>
                  declare
                     I : constant Positive := (if Is_Index then 2 else 1);
                  begin
                     Arg (I);
                     Access_Cell (K (Operand (I)), True);
                  end;
               when Copy_Array | Copy_Variant =>
                  declare
                     Source : constant Location := Locate
                       (Source_Of (U, Item, V),
                        Element_Total (Source_Field_Of (U, Item, V)),
                        Source_Path_Of (U, Item, V));
                  begin
                     Address (Source);
                     Transfer (Source.Count);
                  end;
               when Clear_Array =>
                  Transfer (L.Count, Clear => True);
               when Select_Variant =>
                  declare
                     Which : constant Positive := Variant_Case_Of (U, Item, V);
                     Offset, Count : Bytes;
                  begin
                     Variant_Selected_Payload_Extent
                       (U, L.Shape, Which, Facts, Offset, Count);
                     Plus (Offset);
                     Transfer (Count, Clear => True);
                     Address (L);
                     Const (Bits (Which - 1));
                     Access_Cell (L.Shape.Element, True);
                  end;
               when Fill_Array =>
                  declare
                     Start : constant Bytes :=
                       Bytes (First_Part_Of (U, Item, V)) - 1;
                     Kind : constant Scalar_Name := K (Operand (1));
                     Step : constant Bytes := Bytes (Size (Kind));
                  begin
                     Plus (Start * Step);
                     Save (Scratch);
                     Const (Bits (Bytes (L.Shape.Length) - Start));
                     Save (Temp);
                     Indexed (2, Empty);
                     Indexed (3, Empty);
                     Get (Temp);
                     Op (16#45#);
                     Indexed (16#0D#, 1);
                     Get (Scratch);
                     Arg (1);
                     Access_Cell (Kind, True);
                     Get (Scratch);
                     Plus (Step);
                     Save (Scratch);
                     Get (Temp);
                     Const (1);
                     Op (16#6B#);
                     Save (Temp);
                     Indexed (16#0C#, 0);
                     Op (16#0B#);
                     Op (16#0B#);
                  end;
               when others => raise Compiler_Defect;
            end case;
         end Storage_Op;

         --  Check the whole supplied slice in i64 before storing anything.
         --  Its exclusive end can be 4 GiB, even though its record and
         --  every SP below the record must fit in an i32.
         procedure Prepare_Stack;
         procedure Prepare_Stack is
            procedure Store_Field (Offset : Bytes; Index : Positive);
            procedure Store_Field (Offset : Bytes; Index : Positive) is
            begin
               Get (Temp);
               Plus (Offset);
               Arg (Index);
               Access_Cell (U32, True);
            end Store_Field;
         begin
            Arg (1);
            Op (16#AD#);  --  i64.extend_i32_u
            Arg (2);
            Op (16#AD#);
            Op (16#7C#);  --  i64.add
            Indexed (16#22#, Wide_Temp);
            Indexed (16#3F#, 0);  --  memory.size in pages
            Op (16#AD#);
            Const (16, Wide => True);
            Op (16#86#);  --  i64.shl
            Op (16#56#);  --  i64.gt_u
            Check (Panics.Stack_Exhausted);
            Get (Wide_Temp);
            Const (0 - 16, Wide => True);
            Op (16#83#);  --  align the top down to 16
            Indexed (16#22#, Wide_Temp);
            Arg (1);
            Op (16#AD#);
            Const (Context_Size, Wide => True);
            Op (16#7C#);
            Op (16#54#);  --  top < base + record size
            Check (Panics.Stack_Exhausted);
            Get (Wide_Temp);
            Const (Context_Size, Wide => True);
            Op (16#7D#);
            Op (16#A7#);  --  i32.wrap_i64
            Save (Temp);
            --  Retire suspended calls in the reclaimed slice before
            --  their saved SPs can alias a new context or frame.
            Arg (1);
            Arg (2);
            Indexed (16#10#, Prepare_Index);
            Store_Field (0, 1);
            Store_Field (Entry_Offset, 3);
            Store_Field (Argument_Offset, 4);
            Get (Temp);
         end Prepare_Stack;

         --  All Wasm atomics are sequentially consistent. The width
         --  variants occur in the same order within each opcode family.
         procedure Atomic_Op (Base : Octet; Kind : Scalar_Name);
         procedure Atomic_Op (Base : Octet; Kind : Scalar_Name) is
            Variant : constant Octet :=
              (case Kind is
                  when U32 => 0, when U64 => 1,
                  when U8 => 2, when U16 => 3,
                  when others => raise Compiler_Defect);
            Alignment : constant Octet :=
              (case Kind is
                  when U8 => 0, when U16 => 1,
                  when U32 => 2, when U64 => 3,
                  when others => raise Compiler_Defect);
         begin
            for I in 1 .. Operand_Count (U, Item, V) loop
               Arg (I);
            end loop;
            Indexed (16#FE#, Base + Variant);
            Put (B, Alignment);
            Put (B, 0);
         end Atomic_Op;

         procedure Memory_Op;
         procedure Memory_Op is
            use all type Landin.Memory.Operation;
            M : constant Landin.Memory.Operation :=
              Memory_Operation (U, Item, V);
            Kind : constant Scalar_Name := Memory_Scalar (U, Item, V);
         begin
            if M in Landin.Memory.Stack_Operation then
               if not Browser then
                  raise Compiler_Defect with "unchecked wasm32 stack switch";
               elsif M = Stack_Prepare then
                  Prepare_Stack;
               else
                  --  The switching routine already reserved a nonempty
                  --  frame. JS parks its engine stack and its SP/limit.
                  Arg (1);
                  Indexed (16#23#, SP);
                  Access_Cell (U32, True);
                  Indexed (16#23#, SP);
                  Arg (2);
                  Indexed (16#10#, Switch_Index);
               end if;
               return;
            end if;
            --  Misalignment goes through the Landin panic handler before
            --  any Wasm access (including an atomic engine trap).
            if M in Atomic_Load .. Volatile_Store
              and then Size (Kind) > 1
            then
               Arg (1);
               Const (Bits (Size (Kind) - 1));
               Op (16#71#);
               Check (Panics.Bad_Conversion);
            end if;
            if Browser
              and then M in Atomic_Load .. Atomic_Compare_Exchange
                            | Thread_Fence
            then
               case M is
                  when Atomic_Load => Atomic_Op (16#10#, Kind);
                  when Atomic_Store => Atomic_Op (16#17#, Kind);
                  when Atomic_Add => Atomic_Op (16#1E#, Kind);
                  when Atomic_Exchange => Atomic_Op (16#41#, Kind);
                  when Atomic_Compare_Exchange => Atomic_Op (16#48#, Kind);
                  when Thread_Fence =>
                     Indexed (16#FE#, 3);  --  atomic.fence
                     Put (B, 0);
                  when others => raise Compiler_Defect;
               end case;
               return;
            end if;
            --  The private-memory targets can perform a read-modify-write
            --  using ordinary accesses with no intervening host call.
            case M is
               when Volatile_Load | Atomic_Load =>
                  Arg (1);
                  Access_Cell (Kind, False);
               when Volatile_Store | Atomic_Store =>
                  Arg (1);
                  Arg (2);
                  Access_Cell (Kind, True);
               when Atomic_Add | Atomic_Exchange | Atomic_Compare_Exchange =>
                  Arg (1);
                  Access_Cell (Kind, False);
                  Save (Local (V));
                  if M = Atomic_Compare_Exchange then
                     Get (Local (V));
                     Arg (2);
                     Op (if Size (Kind) = 8 then 16#51# else 16#46#);
                     Indexed (4, Empty);
                  end if;
                  Arg (1);
                  Arg (if M = Atomic_Compare_Exchange then 3 else 2);
                  if M = Atomic_Add then
                     Get (Local (V));
                     Op (if Size (Kind) = 8 then 16#7C# else 16#6A#);
                  end if;
                  Access_Cell (Kind, True);
                  if M = Atomic_Compare_Exchange then
                     Op (16#0B#);
                  end if;
                  Get (Local (V));
               when Compiler_Barrier | Thread_Fence => null;
               when others => raise Compiler_Defect;
            end case;
         end Memory_Op;

         --  The ABI carries failure-set ordinals. Inside a routine a
         --  failure is a normal ranked atom. Translate at both edges.
         procedure Status (Domain : Atom_Set_Id; Incoming : Boolean);
         procedure Status (Domain : Atom_Set_Id; Incoming : Boolean) is
         begin
            Save (Temp);
            Indexed (2, W32);
            if Incoming then
               Const (0);
               Get (Temp);
               Op (16#45#);
               Indexed (16#0D#, 0);
               Op (16#1A#);
            end if;
            for I in 1 .. Atom_Count (U, Domain) loop
               declare
                  N : constant Bits :=
                    Bits (Atom_Code (Atoms, Nth_Atom (U, Domain, I)));
               begin
                  Const (if Incoming then N else Bits (I));
                  Get (Temp);
                  Const (if Incoming then Bits (I) else N);
                  Op (16#46#);
                  Indexed (16#0D#, 0);
                  Op (16#1A#);
               end;
            end loop;
            Op (0);
            Op (16#0B#);
         end Status;

         procedure Invoke (Indirect : Boolean);
         procedure Invoke (Indirect : Boolean) is
            Target : constant Signature_Id := Call_Signature (U, Item, V);
            Status_Slot : constant Slot_Id := Failure_Slot_Of (U, Item, V);
         begin
            if Extra (Target) = 1 then
               Indexed (16#23#, SP);
            end if;
            for I in 1 + Boolean'Pos (Indirect) .. Operand_Count (U, Item, V)
            loop
               Arg (I);
            end loop;
            if Indirect then
               Arg (1);
               Indexed (16#11#, Intern (Target, Item));
               Put (B, 0);
               Statistics.Indirect_Calls := Statistics.Indirect_Calls + 1;
            else
               Indexed (16#10#, Functions (Callee_Of (U, Item, V)));
               Statistics.Direct_Calls := Statistics.Direct_Calls + 1;
            end if;
            if Status_Slot /= No_Slot then
               Status (Signature_Errors (U, Target), True);
               Save (Temp);
               Slot_Address (Status_Slot);
               Get (Temp);
               Access_Cell (U32, True);
               if Extra (Target) = 1 then
                  Get (Temp);
                  Op (16#45#);
                  Indexed (4, Empty);
                  Indexed (16#23#, SP);
                  Access_Cell (K (V), False);
                  Save (Local (V));
                  Op (16#0B#);
               end if;
            elsif K (V) in Scalar_Name then
               Save (Local (V));
            end if;
         end Invoke;

         procedure Return_From (Failed : Boolean);
         procedure Return_From (Failed : Boolean) is
            Result : constant Type_Kind := Result_Of (U, Item);
         begin
            if Failed then
               Arg (1);
               Status (Errors, False);
            else
               if Result in Aggregate | Fixed_Array then
                  Get (0);
                  Slot_Address (Result_Slot (U, Item));
                  Transfer (Slot_Size (Result_Slot (U, Item)));
               elsif Result in Scalar_Name then
                  if Errors /= No_Atom_Set then
                     Get (0);
                  end if;
                  Arg (1);
                  if Errors /= No_Atom_Set then
                     Access_Cell (Result, True);
                  end if;
               end if;
               if Errors /= No_Atom_Set then
                  Const (0);
               end if;
            end if;
            Get (FP);
            Indexed (16#24#, SP);
            Op (16#0F#);
         end Return_From;

         procedure Instruction;
         procedure Instruction is
            Action : constant Opcode := Op_Of (U, Item, V);
            Kind : constant Type_Kind := K (V);
            Wide : constant Boolean := Carrier (Kind) = W64;
         begin
            case Action is
               when Number =>
                  declare
                     N : constant Bits := Bits (Number_Of (U, Item, V));
                  begin
                     if Kind in Float_Name then
                        Real_Const (Kind, N);
                     else
                        Const ((if Is_Negated (U, Item, V) then 0 - N else N),
                               Wide);
                     end if;
                  end;
               when Truth =>
                  Const (Boolean'Pos (Truth_Of (U, Item, V)));
               when Atom =>
                  Const (Bits (Atom_Code (Atoms, Atom_Of (U, Item, V))));
               when Measurement_Kind =>
                  Const (Bits (Measurement_Answer (U, Item, V, Facts)));
               when Load =>
                  Read_Slot (Slot_Of (U, Item, V));
               when Store =>
                  Slot_Address (Slot_Of (U, Item, V));
                  Arg (1);
                  Access_Cell (K (Operand (1)), True);
                  Statistics.Stack_Stores := Statistics.Stack_Stores + 1;
               when Load_Datum | Store_Datum =>
                  Datum_Address (Datum_Of (U, Item, V));
                  if Action = Load_Datum then
                     Access_Cell (Kind, False);
                  else
                     Arg (1);
                     Access_Cell (K (Operand (1)), True);
                  end if;
               when Load_Indirect | Store_Indirect =>
                  Arg (1);
                  if Action = Load_Indirect then
                     Access_Cell (Kind, False);
                  else
                     Arg (2);
                     Access_Cell (K (Operand (2)), True);
                  end if;
               when Place_Address | Storage_Address
                  | Load_Field .. Store_Variant_Field =>
                  Storage_Op (Action);
               when Slice_Address | Empty_Slice_Base =>
                  declare
                     E : constant Targets.Layouts.Field_Extent :=
                       Measure (Slice_Element_Shape (U, Item, V));
                  begin
                     if Action = Empty_Slice_Base then
                        Const (Bits (E.Alignment));
                     else
                        if not Is_Unchecked (U, Item, V) then
                           Arg (4);
                           Arg (2);
                           Op (if Slice_Is_Inclusive (U, Item, V)
                               then 16#4F# else 16#4B#);
                           Guard;
                           Arg (3);
                           Arg (4);
                           Op (16#4B#);
                           Guard;
                        end if;
                        Arg (1);
                        Arg (3);
                        Const (Bits (E.Size));
                        Op (16#6C#);
                        Op (16#6A#);
                     end if;
                  end;
               when Memory_Access =>
                  Memory_Op;
               when Range_Check =>
                  Arg (1);
                  Const (Pattern (Range_Lower (U, Item, V)), Wide);
                  Op ((if Wide then 16#53# else 16#48#)
                      + Boolean'Pos (not Signed (Kind)));
                  Guard;
                  Arg (1);
                  Const (Pattern (Range_Upper (U, Item, V)), Wide);
                  Op ((if Wide then 16#55# else 16#4A#)
                      + Boolean'Pos (not Signed (Kind)));
                  Guard;
                  Arg (1);
               when Bit_Cast =>
                  Arg (1);
                  Op (case Kind is
                         when U32 => 16#BC#, when U64 => 16#BD#,
                         when F32 => 16#BE#, when F64 => 16#BF#,
                         when others => raise Compiler_Defect);
               when Conversion | Pointer_Address | Code_Address =>
                  Convert;
               when Negation =>
                  if Kind in Float_Name then
                     Arg (1);
                     Op (if Kind = F32 then 16#8C# else 16#9A#);
                  else
                     if not Is_Unchecked (U, Item, V) then
                        Arg (1);
                        Const (Pattern (Lowest (Kind, Facts)), Wide);
                        --  For unsigned negation only zero fits.
                        Op ((if Wide then 16#51# else 16#46#)
                            + Boolean'Pos (not Signed (Kind)));
                        Guard;
                     end if;
                     Const (0, Wide);
                     Arg (1);
                     Op (if Wide then 16#7D# else 16#6B#);
                  end if;
               when Half_Conversion =>
                  --  D7981: checking refuses the builtins on wasm32.
                  raise Compiler_Defect with "a binary16 conversion on wasm32";
               when Square_Root =>
                  Arg (1);
                  Op (if Kind = F32 then 16#91# else 16#9F#);
               when Complement =>
                  Arg (1);
                  Const (Bits'Last, Wide);
                  Op (if Wide then 16#85# else 16#73#);
               when Logical_Not =>
                  Arg (1);
                  Op (16#45#);
               when Binary_Kind =>
                  Binary_Op (Action);
               when Choose =>
                  Arg (2);
                  Arg (3);
                  Arg (1);
                  Op (16#1B#);
               when Failure_Test =>
                  Arg (1);
                  Op (16#45#);
                  Op (16#45#);
               when Function_Address =>
                  Const (Bits (Slots (Callee_Of (U, Item, V))));
               when Evidence_Address =>
                  Const (Bits (Evidence (Evidence_Of (U, Item, V))));
               when Evidence_Function | Evidence_Parent =>
                  declare
                     Id : constant Evidence_Id := Evidence_Of (U, Item, V);
                     Index : Positive := Evidence_Entry_Of (U, Item, V);
                  begin
                     Arg (1);
                     if Action = Evidence_Parent then
                        Index := Index + Evidence_Entry_Count (U, Id);
                     elsif Evidence_Is_Erased (U, Id) then
                        Plus (Targets.Any_Table_Offset (Facts));
                        Access_Cell (Usize, False);
                     end if;
                     Plus (Targets.Evidence_Function_Offset (Facts, Index));
                     Access_Cell (Usize, False);
                  end;
               when Evidence_Self =>
                  Get (Local (Nth_Operand (U, Item, Operand (1), 1)));
                  Access_Cell (Usize, False);
               when Call | Indirect_Call =>
                  Invoke (Action = Indirect_Call);
                  return;
               when Jump | Branch =>
                  declare
                     Next : constant Natural := Blocks - Depth + 1;
                     Target : constant Natural :=
                       Natural (Target_Of (U, Item, V));
                     Other : constant Natural :=
                       (if Action = Branch
                        then Natural (Alternative_Of (U, Item, V))
                        else Target);
                  begin
                     if Dispatch then
                        Const (Bits (Target - 1));
                        if Action = Branch then
                           Const (Bits (Other - 1));
                           Arg (1);
                           Op (16#1B#);
                        end if;
                        Save (PC);
                        Indexed (16#0C#, Depth);
                     else
                        if Action = Branch then
                           Arg (1);
                           Indexed (16#0D#, Target - Next);
                        end if;
                        if Other /= Next then
                           Indexed (16#0C#, Other - Next);
                        end if;
                     end if;
                  end;
               when Leave | Fail =>
                  Return_From (Action = Fail);
               when Halt =>
                  Trap (Panics.Unreachable);
               when Assembly | Broadcast .. Fused_Multiply_Add =>
                  raise Compiler_Defect with "unsupported wasm32 intrinsic";
            end case;
            if Kind in Scalar_Name then
               Normalize (Kind);
               Save (Local (V));
               if Validates_Atoms (U, Item, V) then
                  Indexed (2, Empty);
                  if Admits_Reserved_Zero (U, Item, V) then
                     Get (Local (V));
                     Op (16#45#);
                     Indexed (16#0D#, 0);
                  end if;
                  for Run of Runs_Of (U, Atoms, Atom_Set_Of (U, Item, V)) loop
                     Get (Local (V));
                     Const (Bits (Run.Low));
                     Op (16#6B#);
                     Const (Bits (Run.High - Run.Low));
                     Op (16#4D#);
                     Indexed (16#0D#, 0);
                  end loop;
                  Trap (Panics.Bad_Conversion);
                  Op (16#0B#);
               end if;
            end if;
         end Instruction;

      begin
         if Dispatch then
            Check_Decoder_Limit (Branch_Targets, Blocks);
         end if;
         Allocate_Locals;
         Prologue;
         --  Edges in this IR have no implicit parameters. Lowering has
         --  already made the parallel assignments explicit as slot stores.
         --  Each end introduces its corresponding basic block. The
         --  entry needs a label only when the loop dispatches to it.
         if Dispatch then
            Indexed (3, Empty);
            Indexed (2, Empty);
         end if;
         for I in 2 .. Blocks loop
            Indexed (2, Empty);
         end loop;
         if Dispatch then
            Get (PC);
            Indexed (16#0E#, Blocks);
            for I in 1 .. Blocks loop
               Unsigned (B, I - 1);
            end loop;
            Unsigned (B, Blocks);
         end if;
         for I in 1 .. Blocks loop
            if I > 1 or else Dispatch then
               Op (16#0B#);
            end if;
            Depth := Blocks - I;
            for J in 1 .. Length (U, Item, Block_Id (I)) loop
               V := Nth_Value (U, Item, Block_Id (I), J);
               Instruction;
            end loop;
         end loop;
         if Dispatch then
            Op (16#0B#);
            Op (0);
         end if;
         Op (16#0B#);
         Add_Function (Code, B);
         Landin.Build_Reports.Append (Report, Statistics);
      end Routine_Body;

      procedure Browser_Entry;
      procedure Browser_Entry is
         B : Buffer;
         Sig : constant Natural := Void_Type (1);

         procedure Context_Address;
         procedure Context_Address is
         begin
            Put (B, 16#20#);  --  local.get context
            Put (B, 0);
         end Context_Address;

         procedure Load_Field (Offset : Octet);
         procedure Load_Field (Offset : Octet) is
         begin
            Context_Address;
            Put (B, 16#28#);  --  i32.load
            Put (B, 2);
            Put (B, Offset);
         end Load_Field;
      begin
         Enter_Index := Import_Count + Definitions;
         Unsigned (Declarations, Sig);
         Put (B, 0);  --  no locals
         Context_Address;
         Put (B, 16#24#);
         Put (B, SP);
         Load_Field (0);
         Put (B, 16#24#);
         Put (B, Limit);
         Load_Field (Argument_Offset);
         Load_Field (Entry_Offset);
         Put (B, 16#11#);  --  call_indirect entry(argument)
         Unsigned (B, Sig);
         Put (B, 0);
         Put (B, 0);  --  prepared entries are noreturn
         Put (B, 16#0B#);
         Add_Function (Code, B);
         Definitions := Definitions + 1;
      end Browser_Entry;

   begin
      if Wasi or else Browser then
         Collect_Imports;
      end if;
      --  Keep the table private, with slot zero permanently uninitialized.
      Visit_Address_Exposures_Beside_Evidence (U, Mark'Access);
      for Id in Tables loop
         for I in 1 .. Evidence_Entry_Count (U, Id) loop
            if Is_Kept (Kept, Id, I) then
               Mark (Evidence_Entry_Target (U, Id, I));
            end if;
         end loop;
      end loop;
      for Item in Items loop
         if Kind_Of (U, Item) = Routine then
            if Slots (Item) /= 0 then
               Slots_Used := Slots_Used + 1;
               Slots (Item) := Slots_Used;
            end if;
            if Kinds (Item) /= Imported then
               Functions (Item) := Import_Count + Definitions;
               Definitions := Definitions + 1;
               Unsigned
                 (Declarations, Intern (Signature_Of (U, Item), Item));
            end if;
         end if;
      end loop;
      Static_Data;
      Pages := Natural ((Heap_Base + Page - 1) / Page);
      for Item in Items loop
         if Kind_Of (U, Item) = Routine then
            case Kinds (Item) is
               when Local_Body => Routine_Body (Item);
               when Imported => null;
               when Memory_Size | Memory_Grow => Memory_Body (Kinds (Item));
            end case;
         end if;
      end loop;

      --  The command entry is an export. The separate core start
      --  function, when needed, only initializes repeated data.
      if Command then
         declare
            B : Buffer;
         begin
            Unsigned (Declarations, Void_Type (0));
            Start_Index := Import_Count + Definitions;
            Put (B, 0);
            Put (B, 16#10#);
            Unsigned (B, Functions (Main));
            Put (B, 16#10#);
            Unsigned (B, Exit_Index);
            Put (B, 16#00#);  --  proc_exit cannot return
            Put (B, 16#0B#);
            Add_Function (Code, B);
            Definitions := Definitions + 1;
         end;
      elsif Browser then
         Browser_Entry;
      end if;
      if Browser or else Length (Repeats) > 0 then
         declare
            Init : Buffer;
         begin
            Init_Index := Import_Count + Definitions;
            Unsigned (Declarations, Void_Type (0));
            Put (Init, 0);
            Append (Init, Copy_Segments);
            Append (Init, Repeats);
            Put (Init, 16#0B#);
            Add_Function (Code, Init);
            Definitions := Definitions + 1;
         end;
      end if;
      Binary := Null_Unbounded_String;
      Little (Binary, 16#6D73_6100#, 4);
      Little (Binary, 1, 4);
      if Browser then
         Sized (Section, To_Unbounded_String ("landin.pages"));
         Little (Section, Bits (Pages), 4);
         Finish (0);
      end if;
      Unsigned (Section, Natural (Type_Map.Length));
      Append (Section, Types_Body);
      Finish (1);
      if Browser or else Import_Count > 0 then
         Unsigned (Section, Import_Count + Boolean'Pos (Browser));
         Append (Section, Imports);
         if Browser then
            Sized (Section, To_Unbounded_String ("landin"));
            Sized (Section, To_Unbounded_String ("memory"));
            Put (Section, 2);  --  memory import
            Put (Section, 3);  --  shared memory32 with a maximum
            Unsigned (Section, Pages);
            Unsigned (Section, 65_536);
         end if;
         Finish (2);
      end if;
      Unsigned (Section, Definitions);
      Append (Section, Declarations);
      Finish (3);
      Put (Section, 1);
      Put (Section, 16#70#);
      Limits (Slots_Used + 1);
      Finish (4);
      if not Browser then
         Put (Section, 1);
         if Wasi then
            Put (Section, 0);  --  grow up to the engine's memory32 limit
            Unsigned (Section, Pages);
         else
            Limits (Pages);
         end if;
         Finish (5);
      end if;
      Put (Section, (if Browser then 6 else 5));
      Global (Heap_Base);
      Global (Stack_Limit);
      --  The main instance starts with its reserved static TLS region.
      Global (TLS_Base);
      Global (0);
      Global (Heap_Base, Mutable => False);
      if Browser then
         Global (Stack_Limit - TLS_Base, Mutable => False);
      end if;
      Finish (6);
      Put (Section, 2 + Boolean'Pos (Main /= No_Item)
           + (if Browser then 6 else 0));
      Export ("memory", 2, 0);
      Export ("__heap_base", 3, Heap);
      if Command then
         Export ("_start", 0, Start_Index);
      elsif Main /= No_Item then
         Export ("landin_main", 0, Functions (Main));
      end if;
      if Browser then
         Export ("sp", 3, SP);
         Export ("limit", 3, Limit);
         Export ("tls", 3, TLS);
         Export ("tls_size", 3, TLS_Size);
         Export ("init", 0, Init_Index);
         Export ("enter", 0, Enter_Index);
      end if;
      Finish (7);
      if not Browser and then Length (Repeats) > 0 then
         Unsigned (Section, Init_Index);
         Finish (8);
      end if;
      if Slots_Used > 0 then
         Put (Section, 1);
         Put (Section, 0);
         Offset_Expression (Section, 1);
         Unsigned (Section, Slots_Used);
         for Item in Items loop
            if Slots (Item) /= 0 then
               Unsigned (Section, Functions (Item));
            end if;
         end loop;
         Finish (9);
      end if;
      if Browser and then Segments > 0 then
         --  memory.init and data.drop need the data count before code.
         Unsigned (Section, Segments);
         Finish (12);
      end if;
      Unsigned (Section, Definitions);
      Append (Section, Code);
      Finish (10);
      if Segments /= 0 then
         Unsigned (Section, Segments);
         Append (Section, Data);
         Finish (11);
      end if;
   end Emit;
end Landin.Backend.Wasm;
