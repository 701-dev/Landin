--  Comparison build only. Export the verified input to the writer in
--  place of the binary. This private stream has no compatibility promise.
with Landin.Backend.Scalar_Images;
with Landin.Backend.Work_Arrays;
with Landin.IR.Shape_Measurement;
with Landin.Memory;
with Landin.Packed;

package body Landin.Backend.Wasm is
   use Ada.Strings.Unbounded;
   use Landin.IR;
   use Landin.Types;
   use type Targets.Byte_Count;
   use type Landin.Packed.Image;

   subtype Buffer is Unbounded_String;
   subtype Bytes is Targets.Byte_Count;
   subtype Bits is Landin.Packed.Image;
   --  The Wasm targets share their data layout and frame rules.
   Facts : constant Targets.Target_Facts := Targets.Wasm32;
   Maximum : constant Bytes := Targets.Maximum_Object_Size (Facts);
   Page : constant Bytes := 65_536;
   Stack_Size : constant Bytes := 128 * Page;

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

   function Size (K : Scalar_Name) return Positive
     is (Targets.Bytes (Size_Of (K, Facts)));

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
      pragma Unreferenced (Meanings, Report);
      subtype Items is Item_Id range 1 .. Item_Id (Item_Count (U));
      subtype Tables is Evidence_Id range
        1 .. Evidence_Id (Evidence_Count (U));
      Atoms : constant Atom_Codes := Ranked (U);
      package Images is new Scalar_Images (Item_Count (U), Facts, Atoms);
      Cache : IR.Shape_Measurement.Layout_Cache;
      Handler : constant Item_Id :=
        (if Panic = null then No_Item else Panics.Handler (Panic.all));
      function Measure (Shape : Field_Shape)
        return Targets.Layouts.Field_Extent
        is (IR.Shape_Measurement.Cached_Field_Extent
              (Cache, U, Shape, Facts, Maximum));

      Exposed : array (Items) of Boolean := [others => False];
      Detail : Buffer;
      Counting : Boolean := False;
      Fields : Natural := 0;

      procedure Wide (N : Bits);
      procedure Wide (N : Bits) is
         Rest : Bits := N;
         B : Character;
      begin
         if Counting then
            Fields := Fields + 1;
         end if;
         loop
            B := Character'Val (Rest mod 128
                                + (if Rest < 128 then 0 else 128));
            if Counting then
               Append (Detail, B);
            else
               Append (Binary, B);
            end if;
            Rest := Rest / 128;
            exit when Rest = 0;
         end loop;
      end Wide;

      procedure Num (N : Natural);
      procedure Num (N : Natural) is
      begin
         Wide (Bits (N));
      end Num;

      procedure Flag (Value : Boolean);
      procedure Flag (Value : Boolean) is
      begin
         Num (Boolean'Pos (Value));
      end Flag;

      procedure Mark (Id : Item_Id);
      procedure Mark (Id : Item_Id) is
      begin
         Exposed (Id) := True;
      end Mark;

      procedure Dump_Type (Sig : Signature_Id);
      procedure Dump_Type (Sig : Signature_Id) is
         Errors : constant Atom_Set_Id := Signature_Errors (U, Sig);
      begin
         Num (Signature_Parameter_Count (U, Sig));
         for I in 1 .. Signature_Parameter_Count (U, Sig) loop
            declare
               P : constant Signature_Part :=
                 Nth_Signature_Parameter (U, Sig, I);
            begin
               Num (Type_Kind'Pos (P.Kind));
               Flag (P.Convention = Inout_Place);
            end;
         end loop;
         Num (Signature_Result_Count (U, Sig));
         if Signature_Result_Count (U, Sig) = 1 then
            Num (Type_Kind'Pos (Signature_Result (U, Sig).Kind));
         end if;
         if Errors = No_Atom_Set then
            Num (0);
         else
            Num (Atom_Count (U, Errors));
            for I in 1 .. Atom_Count (U, Errors) loop
               Num (Atom_Code (Atoms, Nth_Atom (U, Errors, I)));
            end loop;
         end if;
      end Dump_Type;

      procedure Dump_Data;
      procedure Dump_Data is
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

         --  Each datum ends with tag zero. Offsets are relative to the
         --  datum, including those of nested seeds.
         procedure Write (Pos : Bytes; Value : Bits; N : Positive);
         procedure Write (Pos : Bytes; Value : Bits; N : Positive) is
         begin
            Num (1);
            Wide (Bits (Pos));
            Num (N);
            Wide (Value);
         end Write;

         procedure Relocate
           (Pos : Bytes; Target : Item_Id; N : Positive := 4);
         procedure Relocate
           (Pos : Bytes; Target : Item_Id; N : Positive := 4) is
         begin
            Num (2);
            Wide (Bits (Pos));
            Num (N);
            Num (Natural (Target));
         end Relocate;

         procedure Slice_Data
           (Pos : Bytes; Target : Item_Id; First : Element_Total;
            Element : Field_Shape; Count : Bits);
         procedure Slice_Data
           (Pos : Bytes; Target : Item_Id; First : Element_Total;
            Element : Field_Shape; Count : Bits)
         is
            E : constant Targets.Layouts.Field_Extent := Measure (Element);
         begin
            Num (3);
            Wide (Bits (Pos));
            Num (Natural (Target));
            Wide (Bits (First));
            Wide (Bits (E.Size));
            Num (Natural (E.Alignment));
            Wide (Count);
         end Slice_Data;

         procedure Repeat (Base, Step, Copies : Bytes);
         procedure Repeat (Base, Step, Copies : Bytes) is
         begin
            Num (4);
            Wide (Bits (Base));
            Wide (Bits (Step));
            Wide (Bits (Copies));
         end Repeat;

         procedure Initialize (Item : Item_Id);
         procedure Initialize (Item : Item_Id) is
            Base : constant Bytes := 0;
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
                  if Image.Target /= No_Item then
                     Relocate (Pos, Image.Target, Size (Shape.Element));
                  else
                     Write (Pos,
                       (if Shape.Atoms /= No_Atom_Set then Bits
                          (Atom_Code (Atoms, Declaration_Id (Value)))
                        else Pattern (Value)), Size (Shape.Element));
                  end if;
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
               Relocate (Base, Function_Target (U, Item));
            elsif Address_Target (U, Item) /= No_Item then
               Relocate (Base, Address_Target (U, Item));
            else
               Write (Base, Pattern (Images.Folded (U, Item)), Size (K));
            end if;
         end Initialize;

         function Shared (Id : Evidence_Id) return Boolean
           is (Id > Tables'First
               and then Shares_Evidence_Table (U, Id - 1, Id));

         function Has_Initializer (Item : Item_Id) return Boolean
           is (if Result_Of (U, Item) in Fixed_Array | Aggregate
               then Has_Image (U, Item) or else Has_Slice_Image (U, Item)
               else Signature_Of (U, Item) /= No_Signature
                 or else Address_Target (U, Item) /= No_Item
                 or else Images.Folded (U, Item) /= 0);
      begin
         for Id in Tables loop
            Num (Boolean'Pos (Shared (Id)));
            Num (Evidence_Entry_Count (U, Id));
            Num (Evidence_Parent_Count (U, Id));
         end loop;
         for Item in Items loop
            if Kind_Of (U, Item) = Datum then
               declare
                  E : constant Targets.Layouts.Field_Extent :=
                    Storage_Of (Item);
               begin
                  Wide (Bits (E.Size));
                  Num (Natural (E.Alignment));
                  Num (Boolean'Pos
                    (not Is_Thread_Storage (U, Item)
                     and then Has_Initializer (Item)));
               end;
            end if;
         end loop;
         for Id in Tables loop
            if not Shared (Id) then
               declare
                  E : constant Targets.Layouts.Field_Extent :=
                    Measure (Evidence_Represented (U, Id));
               begin
                  Wide (Bits (E.Size));
                  Num (Natural (E.Alignment));
                  Num (Evidence_Entry_Count (U, Id));
                  for I in 1 .. Evidence_Entry_Count (U, Id) loop
                     Num (if Is_Kept (Kept, Id, I)
                          then Natural (Evidence_Entry_Target (U, Id, I))
                          else 0);
                  end loop;
                  Num (Evidence_Parent_Count (U, Id));
                  for I in 1 .. Evidence_Parent_Count (U, Id) loop
                     Num (Natural (Evidence_Parent_Target (U, Id, I)));
                  end loop;
               end;
            end if;
         end loop;
         for Item in Items loop
            if Kind_Of (U, Item) = Datum
              and then not Is_Thread_Storage (U, Item)
              and then Has_Initializer (Item)
            then
               Initialize (Item);
               Num (0);
            end if;
         end loop;
      end Dump_Data;

      procedure Dump_Routine (Item : Item_Id);
      procedure Dump_Routine (Item : Item_Id) is
         Layout : constant Frame := Frame_Of (U, Item);
         V : Value_Id := IR.No_Value;

         function Slot_Size (Slot : Slot_Id) return Bytes;
         function Slot_Size (Slot : Slot_Id) return Bytes is
            N : Bytes;
            A : Targets.Byte_Alignment;
         begin
            Aggregate_Extent (U, Item, Slot, Facts, N, A);
            return N;
         end Slot_Size;

         procedure Site;
         procedure Site is
         begin
            if Handler /= No_Item then
               Wide (Bits (Panics.Site
                 (Panic.all, (if V = IR.No_Value then Origin_Of (U, Item)
                              else Origin_Of (U, Item, V)),
                  Panics.Out_Of_Range)));
            end if;
         end Site;

         procedure Dump_Storage (Action : Opcode);
         procedure Dump_Storage (Action : Opcode) is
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
            Is_Index : constant Boolean :=
              Action in Load_Element | Store_Element
              or else (Action = Storage_Address
                       and then Storage_Address_Has_Index (U, Item, V));

            procedure Location_Facts (Place : Location);
            procedure Location_Facts (Place : Location) is
            begin
               Num (Storage_Kind'Pos (Place.Base.Kind));
               case Place.Base.Kind is
                  when Module_Datum => Num (Natural (Place.Base.Datum));
                  when Frame_Slot => Num (Natural (Place.Base.Slot));
                  when Runtime_Address => Num (Natural (Place.Base.Address));
               end case;
               Wide (Bits (Place.Offset));
               Wide (Bits (Place.Count));
            end Location_Facts;
         begin
            Location_Facts (L);
            Num (Boolean'Pos (Is_Index));
            Wide (Bits (L.Shape.Length));
            Num (L.Shape.Packing.Bits);
            if L.Shape.Packing.Bits > 0
              and then (Is_Index or else Action in Load_Field | Store_Field)
            then
               declare
                  Set_Id : constant Atom_Set_Id :=
                    (if Is_Index then Array_Element_Shape (U, L.Shape).Atoms
                     else L.Shape.Atoms);
               begin
                  Num (Natural (L.Shape.Packing.First));
                  Num (L.Shape.Packing.Storage);
                  Num (Boolean'Pos (Set_Id /= No_Atom_Set));
                  if Set_Id /= No_Atom_Set then
                     Num (Atom_Count (U, Set_Id));
                     for I in 1 .. Atom_Count (U, Set_Id) loop
                        Wide (Bits (Atom_Code
                           (Atoms, Nth_Atom (U, Set_Id, I))));
                        Wide (Nth_Encoding (U, Set_Id, I));
                     end loop;
                  end if;
               end;
            elsif Is_Index then
               declare
                  Leaf : constant Field_Shape :=
                    Array_Element_Shape (U, L.Shape);
               begin
                  Wide (Bits (Measure (Leaf).Size));
                  if Action /= Storage_Address then
                     Wide (Bits (Path_Offset
                       (U, Leaf, Element_Path_Of (U, Item, V), Facts, Cache)));
                  end if;
               end;
            elsif Action in Copy_Array | Copy_Variant then
               Location_Facts (Locate
                 (Source_Of (U, Item, V),
                  Element_Total (Source_Field_Of (U, Item, V)),
                  Source_Path_Of (U, Item, V)));
            elsif Action = Select_Variant then
               declare
                  Which : constant Positive := Variant_Case_Of (U, Item, V);
                  Offset, Count : Bytes;
               begin
                  Variant_Selected_Payload_Extent
                    (U, L.Shape, Which, Facts, Offset, Count);
                  Num (Which);
                  Wide (Bits (Offset));
                  Wide (Bits (Count));
                  Num (Type_Kind'Pos (L.Shape.Element));
               end;
            elsif Action = Fill_Array then
               Wide (Bits (First_Part_Of (U, Item, V)));
            end if;
         end Dump_Storage;

         procedure Payload (Action : Opcode);
         procedure Payload (Action : Opcode) is
         begin
            case Action is
               when Number =>
                  Wide (Bits (Number_Of (U, Item, V)));
                  Flag (Is_Negated (U, Item, V));
               when Truth =>
                  Flag (Truth_Of (U, Item, V));
               when Atom =>
                  Num (Atom_Code (Atoms, Atom_Of (U, Item, V)));
               when Measurement_Kind =>
                  Wide (Bits (Measurement_Answer (U, Item, V, Facts)));
               when Load | Store =>
                  Num (Natural (Slot_Of (U, Item, V)));
               when Load_Datum | Store_Datum =>
                  Num (Natural (Datum_Of (U, Item, V)));
               when Place_Address | Storage_Address
                  | Load_Field .. Store_Variant_Field =>
                  Dump_Storage (Action);
               when Slice_Address | Empty_Slice_Base =>
                  declare
                     E : constant Targets.Layouts.Field_Extent :=
                       Measure (Slice_Element_Shape (U, Item, V));
                  begin
                     Wide (Bits (E.Size));
                     Num (Natural (E.Alignment));
                     Flag (Action = Slice_Address
                           and then Slice_Is_Inclusive (U, Item, V));
                  end;
               when Memory_Access =>
                  Num (Landin.Memory.Operation'Pos
                       (Memory_Operation (U, Item, V)));
                  Num (Type_Kind'Pos (Memory_Scalar (U, Item, V)));
               when Range_Check =>
                  Wide (Pattern (Range_Lower (U, Item, V)));
                  Wide (Pattern (Range_Upper (U, Item, V)));
               when Function_Address =>
                  Num (Natural (Callee_Of (U, Item, V)));
               when Evidence_Address =>
                  Num (Natural (Evidence_Of (U, Item, V)));
               when Evidence_Function | Evidence_Parent =>
                  declare
                     Id : constant Evidence_Id := Evidence_Of (U, Item, V);
                  begin
                     Num (Evidence_Entry_Of (U, Item, V));
                     Num (Evidence_Entry_Count (U, Id));
                     Flag (Evidence_Is_Erased (U, Id));
                  end;
               when Call | Indirect_Call =>
                  Num (Natural (Call_Signature (U, Item, V)));
                  Num (Natural (Failure_Slot_Of (U, Item, V)));
                  if Action = Call then
                     Num (Natural (Callee_Of (U, Item, V)));
                  end if;
               when Jump | Branch =>
                  Num (Natural (Target_Of (U, Item, V)));
                  if Action = Branch then
                     Num (Natural (Alternative_Of (U, Item, V)));
                  end if;
               when others => null;
            end case;
         end Payload;
      begin
         Wide (Bits (Extent (Layout)));
         Site;
         Num (Type_Kind'Pos (Result_Of (U, Item)));
         Num (Natural (Result_Slot (U, Item)));
         Num (Slot_Count (U, Item));
         for S in Slot_Id range 1 .. Slot_Id (Slot_Count (U, Item)) loop
            Wide (Bits (Slot_Offset (Layout, S)));
            if Is_Aggregate (U, Item, S) or else Is_Array (U, Item, S) then
               Num (0);
               Wide (Bits (Slot_Size (S)));
            else
               Num (Type_Kind'Pos (Type_Of (U, Item, S)));
               Num (Natural (In_Place_Home (U, Item, S)));
            end if;
         end loop;
         Num (Parameter_Count (U, Item));
         for I in 1 .. Parameter_Count (U, Item) loop
            Num (Natural (Nth_Parameter (U, Item, I)));
         end loop;
         Num (Block_Count (U, Item));
         for I in Block_Id range 1 .. Block_Id (Block_Count (U, Item)) loop
            Num (Length (U, Item, I));
            for J in 1 .. Length (U, Item, I) loop
               V := Nth_Value (U, Item, I, J);
               Num (Natural (V));
               Num (Opcode'Pos (Op_Of (U, Item, V)));
               Num (Type_Kind'Pos (Result_Of (U, Item, V)));
               Flag (Is_Unchecked (U, Item, V));
               Site;
               if Handler /= No_Item then
                  Flag (Checks_Representation (U, Item, V));
               end if;
               Num (Operand_Count (U, Item, V));
               for P in 1 .. Operand_Count (U, Item, V) loop
                  Num (Natural (Nth_Operand (U, Item, V, P)));
               end loop;
               if Validates_Atoms (U, Item, V) then
                  declare
                     Runs : constant Code_Runs :=
                       Runs_Of (U, Atoms, Atom_Set_Of (U, Item, V));
                  begin
                     Num (1 + Runs'Length);
                     Flag (Admits_Reserved_Zero (U, Item, V));
                     for R of Runs loop
                        Num (R.Low);
                        Num (R.High);
                     end loop;
                  end;
               else
                  Num (0);
               end if;
               Counting := True;
               Fields := 0;
               Payload (Op_Of (U, Item, V));
               Counting := False;
               Num (Fields);
               Append (Binary, Detail);
               Detail := Null_Unbounded_String;
            end loop;
         end loop;
      end Dump_Routine;

   begin
      Binary := Null_Unbounded_String;
      Flag (Wasi);
      Flag (Browser);
      Num (Natural (Main));
      Num (Natural (Handler));
      Num (Signature_Count (U));
      Num (Item_Count (U));
      Num (Evidence_Count (U));
      if Handler /= No_Item then
         for Reason in Panics.Kind loop
            Num (Panics.Code (Panic.all, Reason));
         end loop;
      end if;
      for S in Signature_Id range 1 .. Signature_Id (Signature_Count (U))
      loop
         Dump_Type (S);
      end loop;
      Visit_Address_Exposures_Beside_Evidence (U, Mark'Access);
      for Id in Tables loop
         for I in 1 .. Evidence_Entry_Count (U, Id) loop
            if Is_Kept (Kept, Id, I) then
               Mark (Evidence_Entry_Target (U, Id, I));
            end if;
         end loop;
      end loop;
      for Item in Items loop
         Flag (Kind_Of (U, Item) = Datum);
         if Kind_Of (U, Item) = Datum then
            Flag (Is_Thread_Storage (U, Item));
         else
            Flag (Exposed (Item));
            Num (Natural (Signature_Of (U, Item)));
            if Is_External (U, Item) then
               declare
                  Name : constant String :=
                    Source.Names.Spelling (Names, Link_Symbol (U, Item));
               begin
                  Num (Name'Length);
                  Append (Binary, Name);
               end;
            else
               Num (0);
            end if;
         end if;
      end loop;
      if Browser then
         for Item in Items loop
            if Kind_Of (U, Item) = Routine
              and then not Is_External (U, Item)
            then
               for V in Value_Id range 1 .. Value_Id (Value_Count (U, Item))
               loop
                  if Op_Of (U, Item, V) = Memory_Access then
                     Num (1 + Landin.Memory.Operation'Pos
                          (Memory_Operation (U, Item, V)));
                  end if;
               end loop;
            end if;
         end loop;
         Num (0);
      end if;
      Dump_Data;
      for Item in Items loop
         if Kind_Of (U, Item) = Routine and then not Is_External (U, Item)
         then
            Dump_Routine (Item);
         end if;
      end loop;
   end Emit;
end Landin.Backend.Wasm;
