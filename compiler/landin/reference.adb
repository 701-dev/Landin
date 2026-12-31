--  Test only. Use binary stdio so every byte survives the comparison.
with Interfaces.C;
with Ada.Strings.Unbounded;
with Landin.Backend.Arm64;
with Landin.Configuration;
with Landin.Driver.Loading;
with Landin.Modules;
with Landin.Platform;
with Landin.Testing.Fakes;
with Landin.Resolution;
with Landin.Checking;
with Landin.Debugging;
with Landin.IR;
with Landin.IR.Control_Flow;
with Landin.IR.Liveness;
with Landin.IR.Layout;
with Landin.IR.Pipeline;
with Landin.IR.Dominance;
with Landin.IR.Effects;
with Landin.IR.Shape_Measurement;
with Landin.IR.Specialization;
with Landin.IR.Inlining;
with Landin.IR.If_Conversion;
with Landin.IR.Hoisting;
with Landin.IR.Simplification;
with Landin.IR.Vector_Slots;
with Landin.IR.Loop_Vectors;
with Landin.IR.Step_Vectors;
with Landin.Targets.Levels;
with Landin.IR.Scalar_Replacement;
with Landin.IR.Compare_Bits;
with Landin.IR.Compare_Origins;
with Landin.IR.In_Place;
with Landin.Build_Reports;
with Landin.IR.Distinct_Scalars;
with Landin.IR.Testing_Support;
with Landin.IR.Verifier;
with Landin.Optimization;
with Landin.Memory;
with Landin.Backend;
with Landin.Backend.C_ABI;
with Landin.Backend.Placement;
with Landin.Backend.X86_64.Allocation;
with Landin.Backend.AAPCS64_ABI;
with Landin.Backend.Arm32_ABI;
with Landin.Backend.RiscV_ABI;
with Landin.Targets.Firmware;
with Landin.Targets.Layouts;
with Landin.Provenance;
with Landin.Stages.Lowering;
with Landin.Types;
with Landin.Stages.Checking;
with Landin.Stages.Show_Constants;
with Landin.Stages.Syntax;
with Landin.Stages.Configuration;
with Landin.Stages.Resolution;
with Landin.Targets;
with Landin.Diagnostics;
with Landin.Diagnostics.Lexical;
with Landin.Diagnostics.Text;
with Landin.Diagnostics.Catalogue;
with Landin.Syntax.Repairs;
with Landin.Layouts;
with Landin.Machine;
with Landin.Syntax.Dump;
with Landin.Syntax.Forest;
with Landin.Syntax.Parser;
with Landin.Source.Sets;
with Landin.Source.Names;
with Landin.Tokens.Lexer;

procedure Reference is
   package S renames Landin.Source;
   subtype Int is Interfaces.C.int;

   function Getchar return Int with Import, Convention => C,
     External_Name => "getchar";
   function Putchar (Byte : Int) return Int with Import, Convention => C,
     External_Name => "putchar";

   procedure Put (Ch : Character);
   procedure Put (Ch : Character) is
      use type Int;
   begin
      if Putchar (Character'Pos (Ch)) < 0 then
         raise Program_Error;
      end if;
   end Put;

   function Size return Natural;
   function Size return Natural is
      High : constant Natural := Natural (Getchar);
      Low  : constant Natural := Natural (Getchar);
   begin
      return High * 256 + Low;
   end Size;

   function Read (Wide : Boolean := False) return String;
   function Read (Wide : Boolean := False) return String is
      High : constant Natural := (if Wide then Size else 0);
      Low  : constant Natural := Size;
   begin
      return Text : String (1 .. High * 65_536 + Low) do
         for Ch of Text loop
            Ch := Character'Val (Getchar);
         end loop;
      end return;
   end Read;

   procedure Number (N : Natural);
   procedure Number (N : Natural) is
   begin
      for Ch of Natural'Image (N) loop
         Put (Ch);
      end loop;
   end Number;

   procedure Dump (Text : String);
   procedure Dump (Text : String) is
   begin
      Number (Text'Length);
      Put (':');
      for Ch of Text loop
         Put (Ch);
      end loop;
   end Dump;

   procedure Show (Item : S.Snapshot);
   procedure Show (Item : S.Snapshot) is
   begin
      Number (Natural (S.Id (Item)));
      Dump (S.Name (Item));
      Dump (S.Text (Item));
      Number (Natural (S.Line_Count (Item)));
      for Offset in 0 .. S.Length (Item) loop
         declare
            P : constant S.Position := S.Position_Of (Item, Offset);
            use type S.Column_Number;
         begin
            Number (Natural (P.Line));
            Number (Natural (P.Column));
            if P.Column = 1 then
               declare
                  Full : constant S.Span := S.Line_Span (Item, P.Line);
                  Trim : constant S.Span := S.Line_Text_Span (Item, P.Line);
               begin
                  Number (Natural (Full.First));
                  Number (Natural (Full.Last));
                  Number (Natural (Trim.First));
                  Number (Natural (Trim.Last));
                  Dump (S.Line_Text (Item, P.Line));
               end;
            end if;
         end;
      end loop;
      Put (ASCII.LF);
   end Show;

   package T renames Landin.Tokens;
   package N renames Landin.Source.Names;
   Names : N.Table;

   procedure Scan (Item : S.Snapshot);
   procedure Scan (Item : S.Snapshot) is
      Stream : T.Token_Stream;

      procedure Extent (Part : S.Span);
      procedure Extent (Part : S.Span) is
         A : constant S.Position := S.Position_Of (Item, Part.First);
         B : constant S.Position := S.Position_Of (Item, Part.Last);
      begin
         Number (Natural (Part.First));
         Number (Natural (Part.Last));
         Number (Natural (A.Line));
         Number (Natural (A.Column));
         Number (Natural (B.Line));
         Number (Natural (B.Column));
      end Extent;

      procedure Name (Id : N.Name_Id);
      procedure Name (Id : N.Name_Id) is
      begin
         Number (Natural (N.Hash (Id)));
         Dump (Names.Spelling (Id));
      end Name;
      use type T.Token_Kind;
   begin
      T.Lexer.Lex (Item, Names, Stream);
      Number (Natural (T.Source_Of (Stream)));
      Number (Natural (T.Count (Stream)));
      Number (T.Space_Count (Stream));
      Number (T.Fault_Count (Stream));
      Number (Names.Count);
      Put (ASCII.LF);
      for Index in 1 .. T.Count (Stream) loop
         declare
            Tok : constant T.Token := T.Token_At (Stream, Index);
            Kind : constant T.Token_Kind := T.Kind (Tok);
         begin
            Put ('T');
            Number (T.Token_Kind'Pos (Kind));
            Extent (T.Where (Tok));
            if Kind = T.Identifier then
               Name (T.Name (Tok));
            elsif Kind = T.Integer_Literal then
               Number (T.Integer_Base'Pos (T.Base (Tok)));
               Extent (T.Digit_Span (Tok));
            elsif Kind in T.Compound_Assign | T.Equal then
               Number
                 (T.Assignment_Operator'Pos (T.Assignment_Operation (Tok)));
            end if;
            Put (ASCII.LF);
         end;
      end loop;
      for Index in 1 .. T.Space_Count (Stream) loop
         declare
            Part : constant T.Space := T.Nth_Space (Stream, Index);
         begin
            Put ('S');
            Number (T.Space_Kind'Pos (T.Kind (Part)));
            Extent (T.Where (Part));
            Put (ASCII.LF);
         end;
      end loop;
      for Index in 1 .. T.Fault_Count (Stream) loop
         declare
            F : constant T.Fault := T.Nth_Fault (Stream, Index);
         begin
            Put ('F');
            Number (T.Fault_Kind'Pos (T.Kind (F)));
            Extent (T.Where (F));
            case T.Kind (F) is
               when T.Unknown_Byte_Run =>
                  Number (Character'Pos (T.First_Byte (F)));
               when T.Capitalised_Identifier =>
                  Name (T.Word (F));
               when T.Malformed_Integer_Run =>
                  Number (Boolean'Pos (T.In_Import_Path (F)));
               when T.Malformed_Float_Literal_Run =>
                  Number (Boolean'Pos (T.Lacks_Point (F)));
                  if T.Lacks_Point (F) then
                     Extent (T.Point_At (F));
                  end if;
               when T.Unterminated_Block_Comment =>
                  Extent (T.Opened_At (F));
               when T.Unterminated_Literal =>
                  Extent (T.Opened_At (F));
                  Number (T.Token_Kind'Pos (T.Refused (F)));
               when others => null;
            end case;
            Put (ASCII.LF);
         end;
      end loop;
   end Scan;

   Sources : aliased S.Sets.Source_Set;
   --  Each local stream is gone before we inspect any tree. Copy in
   --  reverse source order into a fresh compilation so even the name ids
   --  are comparable without the parser's pre-interned vocabulary.
   procedure Trees;
   procedure Trees is
      package X renames Landin.Syntax;
      Originals, Copies, Moved : aliased X.Forest.Table;
      Report : Landin.Diagnostics.Diagnostic_List;
      Fresh  : N.Table;
      use type N.Name_Id;
      use type X.Node_Kind;
   begin
      for Index in 1 .. Sources.Count loop
         declare
            Stream : T.Token_Stream;
         begin
            T.Lexer.Lex (Sources.Get (Sources.Nth (Index)), Names, Stream);
            Originals.Add (Stream, Names, Report);
         end;
      end loop;
      for Index in reverse 1 .. Sources.Count loop
         Copies.Copy_Add (Originals, Sources.Nth (Index), Names, Fresh);
         Copies.Transfer_Next (Moved);
      end loop;
      for Index in 1 .. Moved.Count loop
         declare
            Tree : X.Tree renames Moved.Tree_Of (S.Source_Id (Index)).all;
         begin
            Number (Natural (X.Source_Of (Tree)));
            Number (Natural (X.Root (Tree)));
            Number (X.Import_Count (Tree));
            Put (ASCII.LF);
            for Id in X.Node_Id'(1) .. X.Last_Node (Tree) loop
               Number (Natural (X.Enclosing (Tree, Id)));
               Number (Natural (X.Beside_Slots (Tree, Id)));
               if X.Has_Name (X.Kind (Tree, Id))
                 and then X.Name (Tree, Id) /= N.No_Name
               then
                  Number (Natural (N.Hash (X.Name (Tree, Id))));
                  Dump (Fresh.Spelling (X.Name (Tree, Id)));
               end if;
               if X.Kind (Tree, Id) = X.Integer_Literal then
                  Number (T.Integer_Base'Pos (X.Base (Tree, Id)));
                  Number (Natural (X.Digit_Span (Tree, Id).First));
                  Number (Natural (X.Digit_Span (Tree, Id).Last));
               end if;
               Put (ASCII.LF);
            end loop;
            for Ch of X.Dump.Text (Tree, Fresh) loop
               Put (Ch);
            end loop;
         end;
      end loop;
   end Trees;

   procedure Catalogue;
   procedure Catalogue is
      package C renames Landin.Diagnostics.Catalogue;
   begin
      Number (C.Count);
      Put (ASCII.LF);
      for Code in 1 .. 9_999 loop
         for Name in C.Code_Name loop
            declare
               Item : C.Row renames C.Table (Name);
            begin
               if Natural'Value (Item.Code (2 .. 5)) = Code then
                  Number (Code);
                  Number (Boolean'Pos (C.Warning_Enabled_By_Default (Name)));
                  Number (C.Disposition'Pos (Item.State));
                  Number (Boolean'Pos (Item.Source));
                  Number (Boolean'Pos (Item.Bytes));
                  Number (Item.Least);
                  Number (Item.Most);
                  Number (Item.Notes);
                  Number (Boolean'Pos (Item.Route));
                  Number (C.Fix_Admission'Pos (Item.Fixes));
                  Number (C.Evidence'Pos (Item.Shown_By));
                  Dump (C.Rule (Name));
                  Put (ASCII.LF);
               end if;
            end;
         end loop;
      end loop;
   end Catalogue;

   --  Run the actual stage over in-memory sources on each target.
   procedure Show_Table
     (Data : Landin.Resolution.Table; Words : S.Names.Table);
   procedure Show_Table
     (Data : Landin.Resolution.Table; Words : S.Names.Table) is
      package R renames Landin.Resolution;
   begin
      for I in 1 .. Data.Scope_Count loop
         declare
            Id : constant R.Scope_Id := R.Scope_Id (I);
         begin
            Number (R.Scope_Sort'Pos (Data.Sort_Of (Id)));
            Number (Natural (Data.Enclosing (Id)));
            Put (ASCII.LF);
         end;
      end loop;
      for I in 1 .. Data.Declaration_Count loop
         declare
            Id : constant R.Declaration_Id := R.Declaration_Id (I);
         begin
            Number (Natural (Data.Source_Of (Id)));
            Number (Natural (Data.Node_Of (Id)));
            Number (Natural (Data.Scope_Of (Id)));
            Number (Boolean'Pos (Data.Is_Public (Id)));
            Number (R.Declaration_Sort'Pos (Data.Sort_Of (Id)));
            Number (Natural (Data.Traversal_Owner (Id)));
            Dump (Words.Spelling (Data.Name_Of (Id)));
            Put (ASCII.LF);
         end;
      end loop;
   end Show_Table;

   procedure Show_Meaning
     (Data : Landin.Resolution.Table;
      Tree : Landin.Syntax.Tree; Node : Landin.Syntax.Node_Id);
   procedure Show_Meaning
     (Data : Landin.Resolution.Table;
      Tree : Landin.Syntax.Tree; Node : Landin.Syntax.Node_Id)
   is
      package R renames Landin.Resolution;
      package X renames Landin.Syntax;
      use type R.Verdict;
   begin
      Number (Natural (Data.Declaration_At (X.Source_Of (Tree), Node)));
      Number (Natural (Data.Scope_At (Tree, Node)));
      Number (if Data.Verdict_Of (Tree, Node) = R.Bound
              then Natural (Data.Bound_To (Tree, Node)) else 0);
      Number (Natural (Data.Unresolved_In (Tree, Node)));
      case X.Kind (Tree, Node) is
         when X.Import_Segment | X.Import_Alias_Name
           | X.Import_Selected_Name =>
            declare
               Source : constant S.Source_Id := X.Source_Of (Tree);
               Name : constant S.Names.Name_Id := X.Name (Tree, Node);
            begin
               Number (Natural (Data.Imported_Module_Of (Source, Name)));
               Number (Boolean'Pos (Data.Import_Refused (Source, Name)));
               Number (Natural (Data.Visible
                 (Data.File_Scope_Of (Source), Name)));
               Number (Boolean'Pos (Data.Has_Import (Source, Name)));
               if Data.Has_Import (Source, Name) then
                  Number (Natural
                    (Data.Import_Origin (Source, Name).Where.First));
                  Number (Natural
                    (Data.Import_Origin (Source, Name).Where.Last));
               end if;
            end;
         when X.Return_Source =>
            Number (Data.Source_Parameter_Position (Tree, Node));
         when X.Labeled_Application =>
            Number (R.Application_Class'Pos (Data.Class_Of (Tree, Node)));
            Number (R.Call_Match_State'Pos (Data.Match_Of (Tree, Node)));
         when X.Call_Argument =>
            Number (R.Argument_Role'Pos (Data.Role_Of (Tree, Node)));
            Number (Data.Position_Of (Tree, Node));
         when others => null;
      end case;
   end Show_Meaning;

   procedure Show_Issues
     (Issues : Landin.Diagnostics.Diagnostic_List; Repairs : Boolean);
   procedure Show_Issues
     (Issues : Landin.Diagnostics.Diagnostic_List; Repairs : Boolean) is
      package D renames Landin.Diagnostics;
      procedure Site (Item : D.Label);
      procedure Site (Item : D.Label) is
      begin
         Number (Natural (D.Source_Of (Item)));
         Number (Natural (D.Span_Of (Item).First));
         Number (Natural (D.Span_Of (Item).Last));
      end Site;
   begin
      for I in 1 .. Issues.Count loop
         declare
            Issue : constant D.Diagnostic := Issues.Get (I);
            Code : constant String := D.Code (Issue);
         begin
            Number (Natural'Value (Code (2 .. Code'Last)));
            Site (D.Primary (Issue));
            for J in 1 .. D.Label_Count (Issue) loop
               Site (D.Nth_Label (Issue, J));
            end loop;
            if Repairs then
               Number (D.Fix_Count (Issue));
               for J in 1 .. D.Fix_Count (Issue) loop
                  declare
                     Fix : constant D.Fix := D.Nth_Fix (Issue, J);
                  begin
                     Number (D.Repair'Pos (D.Kind (Fix)));
                     Number (D.Applicability'Pos (D.Level (Fix)));
                     Number (D.Edit_Count (Fix));
                     for K in 1 .. D.Edit_Count (Fix) loop
                        declare
                           Edit : constant D.Edit := D.Nth_Edit (Fix, K);
                        begin
                           Number (Natural (D.Source_Of (Edit)));
                           Number (Natural (D.Span_Of (Edit).First));
                           Number (Natural (D.Span_Of (Edit).Last));
                           for Ch of D.Replacement (Edit) loop
                              Number (Character'Pos (Ch));
                           end loop;
                           Number (256);
                        end;
                     end loop;
                  end;
               end loop;
            end if;
            Put (ASCII.LF);
         end;
      end loop;
   end Show_Issues;

   Tag : constant Natural := Size;
   Target_Plans : constant Boolean := Tag in 64_302 .. 64_305;
   Integrated : constant Boolean := Tag in 64_554 .. 64_801;
   Flags : constant Natural :=
     (if Integrated then (64_801 - Tag) mod 8 else 0);
   Debug_Unit : constant Boolean :=
     Tag in 64_802 .. 64_822 or else (Flags / 2) mod 2 = 1;
   Goal : constant Natural :=
     (if Integrated then 1 + Flags mod 2
      elsif Debug_Unit then (64_822 - Tag) mod 3 else 0);
   System_Index : constant Natural :=
     (if Tag in 64_802 .. 64_822 then (64_822 - Tag) / 3 else 0);
   Request : constant Natural :=
     (if Integrated then 64_853 - (64_801 - Tag) / 8
      elsif not Debug_Unit then Tag
      elsif System_Index < 3 then 64_851 - 5 * System_Index
      else 64_838 - 4 * (System_Index - 3));
   Arm_Routines : constant Boolean := Request in 64_823 .. 64_838;
   Routines : constant Boolean := Request in 64_823 .. 64_853;
   Static_Data : constant Boolean := Request in 64_861 .. 64_867;
   Header : constant Natural :=
     (if Tag = 64_081 then 65_520
      elsif Tag = 64_080 then 65_519
      elsif Target_Plans then 65_385
      elsif Arm_Routines then 65_382 - (64_838 - Request) / 4
      elsif Routines then 65_385 - (64_853 - Request) / 5
      elsif Static_Data then Request + 518 else Request);
   Count  : constant Natural :=
     (if Header >= 65_531 or Header in 65_180 .. 65_529 then Size else Header);
   Prefix_Only : constant Boolean := Header = 65_533;

   procedure Show_Types
     (Work : aliased in out Landin.Stages.Compilation;
      Bodies : Boolean := False);

   --  Run the same rooted request a driver issues. The frame holds a
   --  fake filesystem, including files discovery must never try to parse.
   procedure Project
     (Facts : Landin.Targets.Target_Facts; Bodies : Boolean := False);
   procedure Project
     (Facts : Landin.Targets.Target_Facts; Bodies : Boolean := False) is
      package P renames Landin.Stages;
      package C renames Landin.Configuration;
      package X renames Landin.Syntax;
      package R renames Landin.Resolution;
      package M renames Landin.Modules;
      Work : aliased P.Compilation := P.Create (Facts);
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Roots : Landin.Platform.Path_List;
      Config : P.Configuration.Instance;
      Resolver : P.Resolution.Instance;
      Outcome : P.Stage_Outcome;
      Graph : M.Table renames P.Modules (Work).all;
      Activity : C.Table renames P.Configurations (Work).all;
      Data : R.Table renames P.Meanings (Work).all;
      Stage : Natural := 0;
      First : constant S.Snapshot_Reference := Sources.Get (Sources.Nth (1));

      procedure Show_Node (Tree : X.Tree; Node : X.Node_Id);
      procedure Show_Node (Tree : X.Tree; Node : X.Node_Id) is
         Id : constant S.Source_Id := X.Source_Of (Tree);
      begin
         Number (Natural (Graph.Imported_Module (Id, Node)));
         if Stage > 0 then
            Number (Boolean'Pos (C.Is_Active (Activity, Id, Node)));
            Number (C.Fact_Kind'Pos (C.Fact_At (Activity, Id, Node)));
            if C.Fact_At (Activity, Id, Node) in C.Bool_Fact | C.Integer_Fact
            then
               Number (Natural (C.Fact_Value (Activity, Id, Node)));
            end if;
         end if;
         if Stage = 2 then
            Show_Meaning (Data, Tree, Node);
         end if;
         Put (ASCII.LF);
      end Show_Node;
   begin
      for I in 2 .. Sources.Count loop
         declare
            Item : constant S.Snapshot_Reference :=
              Sources.Get (Sources.Nth (I));
            Key : constant String := S.Name (Item);
            Value : constant String := S.Text (Item);
         begin
            case Key (Key'First) is
               when '@' => Roots.Append (Value);
               when '=' => C.Add_Override
                 (Activity, Key (Key'First + 1 .. Key'Last), Value);
               when '~' => Host.Add_Alias
                 (Key (Key'First + 1 .. Key'Last), Value);
               when '+' => Host.Add_Directory (Value);
               when '!' => Host.Add_Unreadable (Value);
               when '?' => Host.Add_Unlistable_Directory (Value);
               when others => Host.Add_File (Key, Value);
            end case;
         end;
      end loop;
      Landin.Driver.Loading.Load_Reachable_Program
        (Work, Host, Roots, S.Name (First), Library => S.Text (First));
      if not P.Failed (Work) then
         Stage := 1;
         Config.Run (Work, Outcome);
         if not P.Failed (Work) then
            Stage := 2;
            Resolver.Run (Work, Outcome);
         end if;
      end if;
      if Bodies and then P.Failed (Work) and then Stage < 2 then
         --  A fixed assertion can fail during configuration, before
         --  type checking. Use the same refusal frame at both stages.
         Number (P.Report (Work).Count);
         Put (ASCII.LF);
         Show_Issues (P.Report (Work), False);
         return;
      elsif Bodies then
         Show_Types (Work, True);
         return;
      end if;
      Number (Stage);
      Number (Graph.Module_Count);
      Number (Graph.Source_Count);
      Number (P.Report (Work).Count);
      Put (ASCII.LF);
      for Id in M.Entry_Module .. M.Module_Id (Graph.Module_Count) loop
         Dump (Graph.Logical_Path (Id));
         Dump (Graph.Directory_Path (Id));
         Put (ASCII.LF);
      end loop;
      for I in 1 .. Graph.Source_Count loop
         declare
            Id : constant S.Source_Id := P.Nth_Source (Work, I);
            Tree : X.Tree renames
              X.Forest.Tree_Of (P.Trees (Work).all, Id).all;
         begin
            Number (Natural (Graph.Module_Of (Id)));
            Dump (S.Name (P.Source (Work, Id)));
            Number (Natural (X.Last_Node (Tree)));
            Put (ASCII.LF);
            for Node in X.Node_Id'(1) .. X.Last_Node (Tree) loop
               Show_Node (Tree, Node);
            end loop;
         end;
      end loop;
      if Stage = 2 then
         Number (Data.Scope_Count);
         Number (Data.Declaration_Count);
         Put (ASCII.LF);
         Show_Table (Data, P.Identities (Work).all);
      end if;
      Show_Issues (P.Report (Work), Stage = 2);
   end Project;

   procedure Show_Types
     (Work : aliased in out Landin.Stages.Compilation;
      Bodies : Boolean := False) is
      package P renames Landin.Stages;
      package C renames Landin.Checking;
      package T renames Landin.Types;
      package R renames Landin.Resolution;
      package X renames Landin.Syntax;
      Data : R.Table renames P.Meanings (Work).all;
      Map : C.Table renames P.Types (Work).all;
      Checker : P.Checking.Instance;
      Outcome : P.Stage_Outcome;

      --  Use the same projection before and after each verified pass.
      --  The ordinary IR dump deliberately omits origins.
      procedure Wide (N : Landin.Targets.Byte_Count);
      procedure Lowered_Code;
      procedure Lowered_Code is
         package I renames Landin.IR;
         U : I.Unit renames P.Code (Work).all;
         Lower : P.Lowering.Instance;
         procedure C_Plans;
         procedure C_Plans is
            package A renames Landin.Backend.AAPCS64_ABI;
            package X64 renames Landin.Backend.C_ABI;
            package RV renames Landin.Backend.RiscV_ABI;
            package Arm renames Landin.Backend.Arm32_ABI;
            Facts : constant Landin.Targets.Target_Facts := P.Target (Work);
            use type I.Signature_Id;
            use type I.Opcode;

            procedure Show
              (J, K : Natural; Sig : I.Signature_Id);
            procedure Show
              (J, K : Natural; Sig : I.Signature_Id)
            is
               Id : constant I.Item_Id := I.Item_Id (J);
               procedure Start
                 (Count, GP, FP : Natural; Stack : Landin.Targets.Byte_Count);
               procedure Start
                 (Count, GP, FP : Natural; Stack : Landin.Targets.Byte_Count)
               is
               begin
                  Number (1);
                  Number (J);
                  Number (K);
                  Number (Count);
                  Number (GP);
                  Number (FP);
                  Wide (Stack);
                  Put (ASCII.LF);
               end Start;
               procedure X_Part (N : Natural; L : X64.Location);
               procedure X_Part (N : Natural; L : X64.Location) is
               begin
                  Number (2);
                  Number (N);
                  Wide (L.Shape.Size);
                  Number (Natural (L.Shape.Alignment));
                  Number (Boolean'Pos (L.Shape.Aggregate));
                  Number (Boolean'Pos (L.Shape.Memory));
                  Number (Boolean'Pos (L.Indirect));
                  Number (0);
                  Number (L.Shape.Count);
                  Number (Boolean'Pos (L.On_Stack));
                  Wide (L.Stack_At);
                  Number (0);
                  Wide (L.Copy_At);
                  for C in 1 .. 2 loop
                     Number (X64.Eightbyte_Class'Pos (L.Shape.Classes (C)));
                     Number (L.Registers (C));
                  end loop;
                  Put (ASCII.LF);
               end X_Part;
               procedure A_Part (N : Natural; L : A.Location);
               procedure A_Part (N : Natural; L : A.Location) is
               begin
                  Number (2);
                  Number (N);
                  Wide (L.Shape.Size);
                  Number (Natural (L.Shape.Alignment));
                  Number (Boolean'Pos (L.Shape.Aggregate));
                  Number (0);
                  Number (Boolean'Pos (L.Shape.Indirect));
                  Wide (L.Shape.Float_Bytes);
                  Number (L.Shape.Count);
                  Number (Boolean'Pos (L.On_Stack));
                  Wide (L.Stack_At);
                  Number (Boolean'Pos (L.Split));
                  Number (0);
                  for C in 1 .. 4 loop
                     Number (A.Carrier_Class'Pos (L.Shape.Classes (C)));
                     Number (L.Registers (C));
                  end loop;
                  Put (ASCII.LF);
               end A_Part;
               procedure RV_Part (N : Natural; L : RV.Location);
               procedure RV_Part (N : Natural; L : RV.Location) is
               begin
                  Number (2);
                  Number (N);
                  Wide (L.Shape.Size);
                  Number (Natural (L.Shape.Alignment));
                  Number (Boolean'Pos (L.Shape.Aggregate));
                  Number (Boolean'Pos (L.Shape.Indirect));
                  Number (L.Shape.Count);
                  for C in 1 .. L.Shape.Count loop
                     Number (Landin.Types.Type_Kind'Pos
                               (L.Shape.Parts (C).Scalar));
                     Wide (L.Shape.Parts (C).Offset);
                     Wide (L.Shape.Parts (C).Bytes);
                     Number (RV.Carrier_Class'Pos (L.Shape.Parts (C).Class));
                     Number (L.Parts (C).Register);
                     Wide (L.Parts (C).Stack_At);
                  end loop;
                  Put (ASCII.LF);
               end RV_Part;
               procedure Arm_Part (N : Natural; L : Arm.Location);
               procedure Arm_Part (N : Natural; L : Arm.Location) is
               begin
                  Number (2);
                  Number (N);
                  Wide (L.Shape.Size);
                  Number (Natural (L.Shape.Alignment));
                  Number (Boolean'Pos (L.Shape.Composite));
                  Number (Boolean'Pos (L.Shape.Indirect));
                  Number (Arm.Extension'Pos (L.Shape.Extend));
                  Number (Landin.Types.Type_Kind'Pos (L.Shape.Float_Base));
                  Number (L.Shape.Members);
                  Number (L.First_Core);
                  Number (L.Core_Count);
                  Number (L.First_VFP);
                  Number (L.VFP_Count);
                  Wide (L.Stack_At);
                  Wide (L.Stack_Bytes);
                  Put (ASCII.LF);
               end Arm_Part;
            begin
               if Sig = I.No_Signature or else not U.Signature_Uses_C_ABI (Sig)
               then
                  return;
               end if;
               if Tag in 64_304 .. 64_305 then
                  declare
                     Plan : constant RV.Plan :=
                       (if K = 0 then RV.Signature_Plan (U, Sig, Facts)
                        else RV.Call_Plan (U, Id, I.Value_Id (K), Facts));
                  begin
                     Start (Plan.Count, Plan.GP_Used, Plan.FP_Used,
                            Plan.Stack_Bytes);
                     RV_Part (0, Plan.Result);
                     for N in Plan.Arguments'Range loop
                        RV_Part (N, Plan.Arguments (N));
                     end loop;
                  end;
               elsif Target_Plans then
                  declare
                     Plan : constant Arm.Plan :=
                       (if K = 0 then Arm.Signature_Plan (U, Sig, Facts)
                        else Arm.Call_Plan (U, Id, I.Value_Id (K), Facts));
                  begin
                     Start (Plan.Count, Plan.Core_Used, 0, Plan.Stack_Bytes);
                     Arm_Part (0, Plan.Result);
                     for N in Plan.Arguments'Range loop
                        Arm_Part (N, Plan.Arguments (N));
                     end loop;
                  end;
               elsif Header >= 65_383 then
                  declare
                     Plan : constant X64.Plan :=
                       (if K = 0 then X64.Signature_Plan (U, Sig, Facts)
                        else X64.Call_Plan (U, Id, I.Value_Id (K), Facts));
                  begin
                     Start (Plan.Count, Plan.GP_Used, Plan.SSE_Used,
                            Plan.Stack_Bytes);
                     X_Part (0, Plan.Result);
                     for N in Plan.Arguments'Range loop
                        X_Part (N, Plan.Arguments (N));
                     end loop;
                  end;
               else
                  declare
                     Plan : constant A.Plan :=
                       (if K = 0 then A.Signature_Plan (U, Sig, Facts)
                        else A.Call_Plan (U, Id, I.Value_Id (K), Facts));
                  begin
                     Start (Plan.Count, Plan.GP_Used, Plan.FP_Used,
                            Plan.Stack_Bytes);
                     A_Part (0, Plan.Result);
                     for N in Plan.Arguments'Range loop
                        A_Part (N, Plan.Arguments (N));
                     end loop;
                  end;
               end if;
            end Show;
         begin
            if Tag = 64_302 then
               U.Set_Firmware_Profile
                 ((Core => Landin.Targets.Firmware.Cortex_M7,
                   Float => Landin.Targets.Firmware.FPv5_D16, others => <>));
            end if;
            I.Verifier.Verify_Pass (U, Facts);
            for J in 1 .. U.Item_Count loop
               declare
                  Id : constant I.Item_Id := I.Item_Id (J);
               begin
                  if U.Kind_Of (Id) in I.Routine then
                     Show (J, 0, U.Signature_Of (Id));
                  end if;
                  for K in 1 .. U.Value_Count (Id) loop
                     declare
                        V : constant I.Value_Id := I.Value_Id (K);
                     begin
                        if U.Op_Of (Id, V) = I.Call then
                           Show (J, K, U.Signature_Of (U.Callee_Of (Id, V)));
                        elsif U.Op_Of (Id, V) = I.Indirect_Call then
                           Show (J, K, U.Call_Signature (Id, V));
                        end if;
                     end;
                  end loop;
               end;
            end loop;
         end C_Plans;
         procedure Specialize;
         procedure Specialize is
            package D renames I.Dominance;
            package R renames Landin.Build_Reports;
            package O renames Landin.Optimization;
            Profile : constant Natural := (65_506 - Header) / 2;
            Report : R.Report;
            Cache : I.Shape_Measurement.Layout_Cache;
         begin
            I.Verifier.Verify_Pass (U, P.Target (Work));
            for Op in I.Opcode loop
               declare
                  E : constant I.Effects.Effect_Set := I.Effects.Of_Code (Op);
               begin
                  Number (6);
                  Number (I.Opcode'Pos (Op));
                  Number (Boolean'Pos (E.Reads) + 2 * Boolean'Pos (E.Writes)
                    + 4 * Boolean'Pos (E.Calls) + 8 * Boolean'Pos (E.Traps)
                    + 16 * Boolean'Pos (E.Control)
                    + 32 * Boolean'Pos (E.Adjacency));
                  Number (I.Effects.Weight (Op));
                  Put (ASCII.LF);
               end;
            end loop;
            for J in 1 .. U.Item_Count loop
               declare
                  Id : constant I.Item_Id := I.Item_Id (J);
                  Tree : D.Tree;
               begin
                  D.Build (Tree, I.Control_Flow.Make (U, Id));
                  Number (7);
                  Number (J);
                  Number (D.Reached (Tree));
                  Number (D.Evaluation_Steps (Tree));
                  for K in 1 .. U.Block_Count (Id) loop
                     Number (Natural (D.Immediate (Tree, I.Block_Id (K))));
                     Number (D.Position (Tree, I.Block_Id (K)));
                     Number (D.Last_Below (Tree, I.Block_Id (K)));
                     Number (Natural (D.Block_At (Tree, K)));
                  end loop;
                  Put (ASCII.LF);
                  for K in 1 .. U.Evidence_Binding_Count (Id) loop
                     declare
                        B : constant I.Evidence_Binding :=
                          U.Nth_Evidence_Binding (Id, K);
                        E : constant Landin.Targets.Layouts.Field_Extent :=
                          I.Shape_Measurement.Cached_Field_Extent
                            (Cache, U, U.Evidence_Represented (B.Evidence),
                             P.Target (Work), Landin.Targets.Byte_Count'Last);
                     begin
                        Number (8);
                        Number (J);
                        Number (B.Parameter);
                        Number (Natural (B.Evidence));
                        Wide (E.Size);
                        Number (Natural (E.Alignment));
                        Put (ASCII.LF);
                     end;
                  end loop;
               end;
            end loop;
            I.Specialization.Run_On_Verified
              (U, P.Target (Work),
               (O.Objective'Val (Profile / 3),
                O.Specialization_Mode'Val (Profile mod 3)), Report);
            I.Verifier.Verify_Pass (U, P.Target (Work));
            for K in 1 .. Report.Specialization_Count loop
               declare
                  A : constant R.Specialization_Decision :=
                    Report.Nth_Specialization (K);
               begin
                  Number (10);
                  Number (Natural (A.Item));
                  Number (Natural (A.Template));
                  Number (Natural (U.Item_For_Instance (A.Instance_Position)));
                  Number (R.Specialization_Action'Pos (A.Action));
                  Number (R.Decision_Reason'Pos (A.Reason));
                  Number (A.Entry_Calls);
                  Number (A.Loop_Depth);
                  Wide (A.Represented_Bytes);
                  Number (A.Benefit);
                  Number (A.Estimated_Growth);
                  Number (A.Direct_Calls_Made);
                  Number (Boolean'Pos (A.Retains_Evidence_ABI));
                  Number (Boolean'Pos (A.Retains_Fallback));
                  Put (ASCII.LF);
               end;
            end loop;
         end Specialize;

         procedure Analysis;
         procedure Analysis is
            package Flow renames I.Control_Flow;
            package Live renames I.Liveness;
         begin
            for J in 1 .. U.Item_Count loop
               declare
                  Id : constant I.Item_Id := I.Item_Id (J);
                  G : constant Flow.Graph := Flow.Make (U, Id);
                  Depth : constant Live.Count_Vectors.Vector :=
                    Live.Loop_Depths (G);
                  Spans : constant Live.Interval_Vectors.Vector :=
                    Live.Slot_Intervals (U, Id, G);
               begin
                  Number (1);
                  Number (J);
                  Number (G.Count);
                  Number (U.Slot_Count (Id));
                  Put (ASCII.LF);
                  for K in 1 .. G.Count loop
                     declare
                        B : constant I.Block_Id := I.Block_Id (K);
                        Edge : Natural := Flow.First_Predecessor (G, B);
                     begin
                        Number (2);
                        Number (Natural (Flow.Successor (G, B, 1)));
                        Number (Natural (Flow.Successor (G, B, 2)));
                        Number (Depth (K));
                        while Edge /= 0 loop
                           Number (Natural (Flow.Predecessor (G, Edge)));
                           Edge := Flow.Next_Predecessor (G, Edge);
                        end loop;
                        Put (ASCII.LF);
                     end;
                  end loop;
                  for Span of Spans loop
                     Number (3);
                     Number (Span.First);
                     Number (Span.Last);
                     Put (ASCII.LF);
                  end loop;
               end;
            end loop;
         end Analysis;

         procedure Symbol (Name : Landin.Source.Names.Name_Id);
         procedure Symbol (Name : Landin.Source.Names.Name_Id) is
            use type Landin.Source.Names.Name_Id;
         begin
            if Name = Landin.Source.Names.No_Name then
               Number (0);
            else
               declare
                  Word : constant String :=
                    P.Identities (Work).Spelling (Name);
               begin
                  Number (Word'Length);
                  for Ch of Word loop
                     Number (Character'Pos (Ch));
                  end loop;
               end;
            end if;
         end Symbol;

         procedure Fold (N : T.Folded);
         procedure Fold (N : T.Folded) is
            use type T.Folded;
         begin
            Number (Boolean'Pos (N < 0));
            Wide (Landin.Targets.Byte_Count (abs N));
         end Fold;

         procedure Storage (Place : I.Storage);
         procedure Storage (Place : I.Storage) is
         begin
            Number (I.Storage_Kind'Pos (Place.Kind));
            case Place.Kind is
               when I.Module_Datum => Number (Natural (Place.Datum));
               when I.Frame_Slot => Number (Natural (Place.Slot));
               when I.Runtime_Address => Number (Natural (Place.Address));
            end case;
         end Storage;

         procedure Path (Steps : I.Path_Step_Array);
         procedure Path (Steps : I.Path_Step_Array) is
         begin
            Number (Steps'Length);
            for Step of Steps loop
               for Ch of I.Part_Position'Image (Step.Field) loop
                  Put (Ch);
               end loop;
               Number (Step.Case_Index);
            end loop;
         end Path;

         procedure Site (At_Node : Landin.Provenance.Origin);
         procedure Site (At_Node : Landin.Provenance.Origin) is
         begin
            Number (Natural (At_Node.Source));
            Number (Natural (At_Node.Where.First));
            Number (Natural (At_Node.Where.Last));
            Put (ASCII.LF);
         end Site;

         procedure Inline_Calls (Profile : Natural);
         procedure Inline_Calls (Profile : Natural) is
            package B renames Landin.Build_Reports;
            Report : B.Report;
         begin
            I.Verifier.Verify_Pass (U, P.Target (Work));
            I.Inlining.Run_On_Verified
              (U, P.Target (Work),
               Landin.Optimization.Objective'Val (Profile),
               Report);
            I.Verifier.Verify_Pass (U, P.Target (Work));
            for K in 1 .. Report.Copy_Count loop
               declare
                  D : constant B.Copy_Decision := Report.Nth_Copy (K);
               begin
                  Number (10);
                  Number (Natural (D.Caller));
                  Number (Natural (D.Callee));
                  Number (B.Copy_Reason'Pos (D.Reason));
                  Number (D.Weight);
                  Number (D.Depth);
                  Number (Natural (D.Within));
                  Site (D.Site);
               end;
            end loop;
         end Inline_Calls;

         procedure Origins;
         procedure Origins is
         begin
            for J in 1 .. U.Item_Count loop
               declare
                  Id : constant I.Item_Id := I.Item_Id (J);
               begin
                  for K in 1 .. U.Inline_Site_Count (Id) loop
                     declare
                        S : constant I.Inline_Site :=
                          U.Nth_Inline_Site (Id, K);
                     begin
                        Number (11);
                        Number (J);
                        Number (K);
                        Number (Natural (S.Callee));
                        Number (S.Parent);
                        Number (Natural (S.Scope));
                        Site (S.Call);
                     end;
                  end loop;
                  for K in 1 .. U.Source_Alias_Count (Id) loop
                     declare
                        A : constant I.Source_Alias :=
                          U.Nth_Source_Alias (Id, K);
                     begin
                        Number (12);
                        Number (J);
                        Number (U.Alias_Inlined_At (Id, K));
                        Number (U.Alias_Inlined_Origin (Id, K));
                        Number (Natural (U.Alias_Inlined_Parameter (Id, K)));
                        Number (Natural (A.Binding));
                        Storage (A.Place);
                        Number (A.Field);
                        Path (U.Source_Alias_Path (Id, K));
                        Number (Boolean'Pos (A.Initialized_On_Entry));
                        Site (A.Site);
                     end;
                  end loop;
                  for K in 1 .. U.Slot_Count (Id) loop
                     declare
                        S : constant I.Slot_Id := I.Slot_Id (K);
                     begin
                        Number (13);
                        Number (J);
                        Number (K);
                        Number (U.Inlined_At (Id, S));
                        Number (Natural (U.Inlined_Origin (Id, S)));
                        Put (ASCII.LF);
                     end;
                  end loop;
                  for K in 1 .. U.Block_Count (Id) loop
                     Number (14);
                     Number (J);
                     Number (K);
                     Number (U.Inlined_At (Id, I.Block_Id (K)));
                     Put (ASCII.LF);
                  end loop;
               end;
            end loop;
         end Origins;

         procedure Homes;
         procedure Homes is
            Profile : constant Natural := (65_482 - Header) / 2;
            Objective : constant Landin.Optimization.Objective :=
              Landin.Optimization.Objective'Val (Natural'Min (Profile, 2));
            procedure Slots (Tag : Natural);
            procedure Slots (Tag : Natural) is
            begin
               for J in 1 .. U.Item_Count loop
                  declare
                     Id : constant I.Item_Id := I.Item_Id (J);
                  begin
                     for K in 1 .. U.Slot_Count (Id) loop
                        declare
                           S : constant I.Slot_Id := I.Slot_Id (K);
                        begin
                           Number (Tag);
                           Number (J);
                           Number (K);
                           Number (Boolean'Pos (U.Is_Vector_Slot (Id, S)));
                           Number (Natural (U.First_Piece (Id, S)));
                           Put (ASCII.LF);
                        end;
                     end loop;
                  end;
               end loop;
            end Slots;
         begin
            if Profile = 5 then
               Inline_Calls (2);
            end if;
            I.Verifier.Verify_Pass (U, P.Target (Work));
            Slots (15);
            I.Vector_Slots.Run_On_Verified
              (U, P.Target (Work), Objective, Lanes_Only => Profile = 4);
            I.Verifier.Verify_Pass (U, P.Target (Work));
            if Profile /= 4 then
               I.Scalar_Replacement.Replace
                 (U, P.Target (Work), Profile = 3, Objective);
               I.Verifier.Verify_Pass (U, P.Target (Work));
            end if;
            Slots (16);
            Origins;
         end Homes;

         procedure Projection;
         procedure Projection is
         begin
            for J in 1 .. U.Item_Count loop
               declare
                  Id : constant I.Item_Id := I.Item_Id (J);
               begin
                  Number (1);
                  Number (Natural (U.Declares (Id)));
                  Number (I.Item_Kind'Pos (U.Kind_Of (Id)));
                  Number (T.Type_Kind'Pos (U.Result_Of (Id)));
                  Number (U.Parameter_Count (Id));
                  Number (Natural (U.Result_Slot (Id)));
                  Number (Boolean'Pos
                    (U.Kind_Of (Id) in I.Routine and then
                     U.Signature_Never_Returns (U.Signature_Of (Id))));
                  Number (if U.Has_Bool_Image (Id)
                          then Natural (U.Bool_Image (Id)) else 0);
                  if U.Is_External (Id)
                    or else (U.Kind_Of (Id) in I.Routine and then
                             U.Signature_Uses_C_ABI (U.Signature_Of (Id)))
                  then
                     Symbol (U.Link_Symbol (Id));
                     Number (Boolean'Pos (U.Is_External (Id)));
                     Number (Boolean'Pos
                       (U.Signature_Uses_C_ABI (U.Signature_Of (Id))));
                  end if;
                  if Natural (U.Generic_Template_Of (Id)) /= 0 then
                     Number (Natural (U.Generic_Template_Of (Id)));
                  end if;
                  Site (U.Origin_Of (Id));
                  if Header in 65_180 .. 65_512 then
                     Number (9);
                     for K in 1 .. U.Parameter_Count (Id) loop
                        Number (Natural (U.Nth_Parameter (Id, K)));
                     end loop;
                     Put (ASCII.LF);
                  end if;
                  if U.Kind_Of (Id) not in I.Routine
                    and then U.Result_Of (Id) in T.Fixed_Array | T.Aggregate
                    and then U.Has_Image (Id)
                  then
                     Number (5);
                     if U.Result_Of (Id) in T.Fixed_Array
                       and then U.Is_Repeated_Image (Id)
                     then
                        Number (1);
                        Fold (U.Repeated_Image_Value (Id));
                        for K in 1 .. Natural (U.Image_Prefix_Length (Id)) loop
                           Fold (U.Nth_Image (Id, I.Part_Position (K)));
                        end loop;
                     else
                        Number (0);
                        for K in 1 .. Natural (U.Image_Length (Id)) loop
                           if U.Result_Of (Id) in T.Fixed_Array then
                              Fold (U.Nth_Image (Id, I.Part_Position (K)));
                           elsif K <= U.Field_Count (Id) then
                              Fold (U.Nth_Field_Image (Id, K));
                           else
                              Fold (U.Nth_Aggregate_Image_Element
                                (Id,
                                   I.Part_Position (K - U.Field_Count (Id))));
                           end if;
                        end loop;
                     end if;
                     for K in 1 .. U.Aggregate_Field_Image_Count (Id) loop
                        declare
                           Part : constant I.Aggregate_Field_Image :=
                             U.Nth_Image_Descriptor (Id, K);
                        begin
                           Number (I.Field_Image_Form'Pos (Part.Form));
                           Number (Part.Offset);
                           Number (Part.Count);
                           Fold (Part.Value);
                           Number (Natural (Part.Target));
                           Number (Boolean'Pos (Part.Slice));
                           Wide (Landin.Targets.Byte_Count (Part.Slice_First));
                        end;
                     end loop;
                     Put (ASCII.LF);
                  end if;
                  for K in 1 .. U.Slot_Count (Id) loop
                     declare
                        S : constant I.Slot_Id := I.Slot_Id (K);
                     begin
                        Number (2);
                        Number (Natural (U.Declares (Id, S)));
                        if U.Is_Array (Id, S) then
                           Number (T.Type_Kind'Pos (T.Fixed_Array));
                           Number (T.Type_Kind'Pos
                             (U.Slot_Array_Element (Id, S)));
                           for Ch of I.Element_Total'Image
                             (U.Slot_Array_Length (Id, S))
                           loop
                              Put (Ch);
                           end loop;
                        elsif U.Is_Aggregate (Id, S) then
                           Number (T.Type_Kind'Pos (T.Aggregate));
                           Number (U.Slot_Field_Count (Id, S));
                           for F in 1 .. U.Slot_Field_Count (Id, S) loop
                              declare
                                 Shape : constant I.Field_Shape :=
                                   U.Nth_Slot_Field_Shape (Id, S, F);
                              begin
                                 if Shape.Packing.Bits > 0 then
                                    Number (4);
                                    Number (Natural (Shape.Packing.First));
                                    Number (Shape.Packing.Bits);
                                    Number (Shape.Packing.Storage);
                                 end if;
                                 Number (I.Field_Shape_Kind'Pos (Shape.Kind));
                                 Number (T.Type_Kind'Pos (Shape.Element));
                                 for Ch of I.Element_Total'Image (Shape.Length)
                                 loop
                                    Put (Ch);
                                 end loop;
                              end;
                           end loop;
                        else
                           Number (T.Type_Kind'Pos (U.Type_Of (Id, S)));
                           if U.Is_Address (Id, S) then
                              Number (1);
                           end if;
                        end if;
                        if U.Is_Vector_Slot (Id, S) then
                           Number (1);
                        end if;
                        if Header in 65_180 .. 65_512 then
                           Number (Natural (U.First_Piece (Id, S)));
                        end if;
                        Site (U.Origin_Of (Id, S));
                     end;
                  end loop;
                  for K in 1 .. U.Block_Count (Id) loop
                     Number (3);
                     Number (Natural (U.Scope_Of (Id, I.Block_Id (K))));
                     Site (U.Origin_Of (Id, I.Block_Id (K)));
                  end loop;
                  for K in 1 .. U.Value_Count (Id) loop
                     declare
                        V : constant I.Value_Id := I.Value_Id (K);
                        Op : constant I.Opcode := U.Op_Of (Id, V);
                     begin
                        Number (4);
                        Number (Natural (U.Block_Of (Id, V)));
                        Number (I.Opcode'Pos (Op));
                        Number (T.Type_Kind'Pos (U.Result_Of (Id, V)));
                        Number (Boolean'Pos (U.Is_Unchecked (Id, V)));
                        case Op is
                           when I.Number =>
                              for Ch of T.Magnitude'Image (U.Number_Of (Id, V))
                              loop
                                 Put (Ch);
                              end loop;
                              Number (Boolean'Pos (U.Is_Negated (Id, V)));
                           when I.Truth =>
                              Number (Boolean'Pos (U.Truth_Of (Id, V)));
                           when I.Extract_Lane | I.Insert_Lane =>
                              Number (U.Lane_Index_Of (Id, V));
                           when I.Load_Indirect | I.Store_Indirect =>
                              if Header <= 65_482 then
                                 Number (Natural
                                   (U.Indirect_Address_Slot (Id, V)));
                              end if;
                           when I.Load | I.Store =>
                              Number (Natural (U.Slot_Of (Id, V)));
                           when I.Load_Datum | I.Store_Datum =>
                              Number (Natural (U.Datum_Of (Id, V)));
                           when I.Atom =>
                              Number (Natural (U.Atom_Of (Id, V)));
                           when I.Function_Address | I.Call
                             | I.Indirect_Call =>
                              if Op not in I.Indirect_Call then
                                 Number (Natural (U.Callee_Of (Id, V)));
                              end if;
                              if Op in I.Call | I.Indirect_Call and then
                                Natural (U.Failure_Slot_Of (Id, V)) /= 0
                              then
                                 Number (0);
                                 Number (Natural (U.Failure_Slot_Of (Id, V)));
                              end if;
                           when I.Evidence_Address | I.Evidence_Function
                              | I.Evidence_Parent =>
                              Number (Natural (U.Evidence_Of (Id, V)));
                              if Op not in I.Evidence_Address then
                                 Number (U.Evidence_Entry_Of (Id, V));
                              end if;
                           when I.Storage_Address | I.Place_Address
                              | I.Load_Field .. I.Store_Variant_Field =>
                              if Op in I.Copy_Array | I.Copy_Variant then
                                 Storage (U.Source_Of (Id, V));
                                 Number (U.Source_Field_Of (Id, V));
                                 Path (U.Source_Path_Of (Id, V));
                              end if;
                              if Op in I.Load_Field .. I.Store_Element then
                                 if U.Reaches_A_Slot (Id, V) then
                                    Number (1);
                                    Number (Natural (U.Slot_Of (Id, V)));
                                 else
                                    Number (0);
                                    Number (Natural (U.Datum_Of (Id, V)));
                                 end if;
                              elsif Op in I.Load_Variant_Tag
                                | I.Load_Variant_Field
                              then
                                 Storage (U.Source_Of (Id, V));
                              else
                                 Storage (U.Destination_Of (Id, V));
                              end if;
                              if Op in I.Load_Field | I.Store_Field then
                                 for Ch of I.Part_Position'Image
                                   (U.Field_Of (Id, V))
                                 loop
                                    Put (Ch);
                                 end loop;
                              else
                                 Number (U.Element_Field_Of (Id, V));
                              end if;
                              Path (U.Path_Of (Id, V));
                              if Op in I.Load_Element | I.Store_Element then
                                 Path (U.Element_Path_Of (Id, V));
                                 Number (U.Variant_Case_Of (Id, V));
                                 Number
                                   (U.Variant_Payload_Field_Of (Id, V));
                              end if;
                              if Op in I.Select_Variant
                                | I.Load_Variant_Field | I.Store_Variant_Field
                              then
                                 Number (U.Variant_Case_Of (Id, V));
                                 if Op not in I.Select_Variant then
                                    Number
                                      (U.Variant_Payload_Field_Of (Id, V));
                                 end if;
                              end if;
                              if Op in I.Fill_Array then
                                 for Ch of I.Part_Position'Image
                                   (U.First_Part_Of (Id, V))
                                 loop
                                    Put (Ch);
                                 end loop;
                              end if;
                           when I.Jump | I.Branch =>
                              Number (Natural (U.Target_Of (Id, V)));
                              if Op in I.Branch then
                                 Number (Natural (U.Alternative_Of (Id, V)));
                              end if;
                           when I.Slice_Address | I.Empty_Slice_Base =>
                              if Op in I.Slice_Address then
                                 Number (Boolean'Pos
                                   (U.Slice_Is_Inclusive (Id, V)));
                              end if;
                              Number (T.Type_Kind'Pos
                                (U.Slice_Element_Shape (Id, V).Element));
                           when I.Range_Check =>
                              Fold (U.Range_Lower (Id, V));
                              Fold (U.Range_Upper (Id, V));
                           when I.Assembly =>
                              Symbol (U.Assembly_Text (Id, V));
                              Number (U.Assembly_Operand_Count (Id, V));
                              for K in 1 ..
                                   U.Assembly_Operand_Count (Id, V) loop
                                 declare
                                    A : constant I.Assembly_Operand :=
                                      U.Nth_Assembly_Operand (Id, V, K);
                                 begin
                                    Number (I.Assembly_Direction'Pos
                                      (A.Direction));
                                    Symbol (A.Name);
                                    Number (T.Type_Kind'Pos (A.Kind));
                                    Number (Natural (A.Output));
                                    Number (A.Width);
                                    for Ch of I.Register_Of (A) loop
                                       Number (Character'Pos (Ch));
                                    end loop;
                                 end;
                              end loop;
                           when I.Memory_Access =>
                              Number (Landin.Memory.Operation'Pos
                                (U.Memory_Operation (Id, V)));
                              Number (T.Type_Kind'Pos (U.Memory_Scalar (Id, V))
                                + 256 * Landin.Memory.Ordering'Pos
                                  (U.Memory_Order (Id, V))
                                + 65536 * Landin.Memory.Ordering'Pos
                                  (U.Memory_Order (Id, V, True)));
                           when I.Measurement_Kind =>
                              if U.Is_Aggregate_Measurement (Id, V) then
                                 Number (T.Type_Kind'Pos (T.Aggregate));
                                 declare
                                    L : constant Landin.Targets.Layouts.Plan :=
                                      Landin.Backend.Measurement_Layout
                                        (U, Id, V, P.Target (Work));
                                 begin
                                    Number (L.Count);
                                    Wide (L.Size);
                                    Number (Natural (L.Alignment));
                                    for Offset of L.Offsets loop
                                       Wide (Offset);
                                    end loop;
                                 end;
                                 if Op in I.Measure_Offset then
                                    Path (U.Path_Of (Id, V));
                                 end if;
                              else
                                 Number (T.Type_Kind'Pos
                                   (U.Measured_Of (Id, V)));
                              end if;
                           when others => null;
                        end case;
                        if U.Is_Vector (Id, V) then
                           Number (U.Lanes_Of (Id, V));
                           Number (T.Type_Kind'Pos (U.Lane_Type_Of (Id, V)));
                           if Op in I.Lanewise then
                              Number (I.Opcode'Pos (U.Lane_Op_Of (Id, V)));
                           end if;
                        end if;
                        for A in 1 .. U.Operand_Count (Id, V) loop
                           Number (Natural (U.Nth_Operand (Id, V, A)));
                        end loop;
                        Site (U.Origin_Of (Id, V));
                     end;
                  end loop;
               end;
            end loop;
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

         procedure Show_Homes;
         procedure Show_Homes is
         begin
            for J in 1 .. U.Item_Count loop
               declare
                  Id : constant I.Item_Id := I.Item_Id (J);
               begin
                  for K in 1 .. U.Parameter_Count (Id) loop
                     declare
                        S : constant I.Slot_Id := U.Nth_Parameter (Id, K);
                     begin
                        Number (30);
                        Number (J);
                        Number (Natural (S));
                        Number (Natural (U.In_Place_Home (Id, S)));
                        Put (ASCII.LF);
                     end;
                  end loop;
               end;
            end loop;
         end Show_Homes;

         procedure Placement (Speed : Boolean);
         procedure Placement (Speed : Boolean) is
            package M renames Landin.Backend.Placement;
         begin
            for J in 1 .. U.Item_Count loop
               declare
                  Id : constant I.Item_Id := I.Item_Id (J);
                  Blocks : constant Natural := U.Block_Count (Id);
                  Slots : constant Natural := U.Slot_Count (Id);
                  Count : constant Natural := U.Value_Count (Id);
                  Heads, Within : Landin.Backend.Home_Mask (1 .. Blocks);
               begin
                  if Blocks > 0 then
                     Number (39);
                     Number (J);
                     Put (ASCII.LF);
                     M.Find_Loop_Heads (U, Id, Heads, Within);
                     for Policy in 0 .. 7 loop
                        declare
                           A : M.Usage (Count, Slots, Count + 1);
                           Calls : M.Counts renames A.Calls_Before.Data.all;
                        begin
                           M.Measure
                             (U, Id, Speed, A,
                              Debugger_Spans => Policy mod 2 = 1,
                              Free_Carriers => Policy / 2 mod 2 = 1,
                              Vectors => Policy >= 4);
                           Number (40);
                           Number (Policy);
                           Number (Boolean'Pos (A.C_Entry));
                           Number (Boolean'Pos (A.Has_Assembly));
                           Number (A.Traffic);
                           Number (Slots);
                           Number (Count);
                           Number (Blocks);
                           Number (Calls (1));
                           Put (ASCII.LF);
                           for K in 1 .. Slots loop
                              Number (41);
                              Number (Boolean'Pos (A.Eligible.Data (K)));
                              Number (A.Parameter_Of.Data (K));
                              Number (A.Uses.Data (K));
                              Number (A.Weights.Data (K));
                              Number (A.First_Use.Data (K));
                              Number (A.Last_Use.Data (K));
                              Number (A.First_Block.Data (K));
                              Number (Boolean'Pos (A.Across_Blocks.Data (K)));
                              Number (A.Spans (K).First);
                              Number (A.Spans (K).Last);
                              Put (ASCII.LF);
                           end loop;
                           for K in 1 .. Count loop
                              declare
                                 V : constant I.Value_Id := I.Value_Id (K);
                                 Pos : constant Positive := A.Starts.Data (K);
                                 Last : constant Positive := A.Lasts.Data (K);
                              begin
                                 Number (42);
                                 Number (Natural (U.Block_Of (Id, V)));
                                 Number (Pos);
                                 Number (Last);
                                 Number (A.Written_After.Data (K));
                                 Number (Boolean'Pos
                                   (A.Address_Required.Data (K)));
                                 Number (Boolean'Pos
                                   (Last > Pos + 1 and then
                                    Calls (Last) > Calls (Pos + 1)));
                                 Put (ASCII.LF);
                              end;
                           end loop;
                           for K in 1 .. Count loop
                              Number (43);
                              Number (A.Sequence.Data (K));
                              Number (Calls (K + 1));
                              Put (ASCII.LF);
                           end loop;
                           for K in 1 .. Blocks loop
                              Number (44);
                              Number (Boolean'Pos (Heads (K)));
                              Number (Boolean'Pos (Within (K)));
                              Put (ASCII.LF);
                           end loop;
                        end;
                     end loop;
                  end if;
               end;
            end loop;
         end Placement;

         procedure Allocation (Options : Landin.Optimization.Options);
         procedure Allocation (Options : Landin.Optimization.Options) is
            package X renames Landin.Backend.X86_64.Allocation;
            package B renames Landin.Backend;
            use type X.Location_Kind;
            Facts : constant Landin.Targets.Target_Facts := P.Target (Work);

            procedure Show
              (Loc : X.Location; Offset : Landin.Targets.Byte_Count);
            procedure Show
              (Loc : X.Location; Offset : Landin.Targets.Byte_Count)
            is
            begin
               Number (X.Location_Kind'Pos (Loc.Kind));
               Number (Landin.Targets.Bytes (Loc.Size));
               Number (if Loc.Kind = X.SSE
                       then 12 + X.SSE_Register'Pos (Loc.Float_Register)
                       else X.Register_Id'Pos (Loc.Register));
               Number (Loc.Home);
               Number (Natural (Loc.From));
               Number (Natural (Loc.Through));
               Number (Boolean'Pos (Loc.Address_Required));
               Number (Boolean'Pos (Loc.Forwarded));
               Number (Boolean'Pos (Loc.Zero_Extended));
               Wide (Offset);
               Put (ASCII.LF);
            end Show;
         begin
            for J in 1 .. U.Item_Count loop
               if U.Block_Count (I.Item_Id (J)) > 0
                 and then not Landin.Backend.X86_64.Frame_Is_Addressable
                   (U, I.Item_Id (J), Facts, Options)
               then
                  Number (51);
                  Number (J);
                  Put (ASCII.LF);
               elsif U.Block_Count (I.Item_Id (J)) > 0 then
                  declare
                     Id : constant I.Item_Id := I.Item_Id (J);
                     Plan : constant X.Plan := X.Make (U, Id, Facts, Options);
                     F : constant B.Frame :=
                       X.Frame_For (U, Id, Facts, Plan, Options);
                  begin
                     Number (45);
                     Number (J);
                     Number (Plan.Slots);
                     Number (Plan.Values);
                     Number (Plan.Spill_Homes);
                     Wide (B.Spill_Bytes (F));
                     Number (X.Save_Count (Plan));
                     Wide (B.Save_Bytes (F));
                     Wide (B.Extent (F));
                     for Reg in X.Saved_Register loop
                        if Plan.Used (Reg) then
                           Wide (B.Save_Offset (F, X.Save_Index (Plan, Reg)));
                        else
                           Number (0);
                        end if;
                     end loop;
                     for Reg in X.SSE_Register loop
                        Number (Boolean'Pos (Plan.Used_SSE (Reg)));
                     end loop;
                     Put (ASCII.LF);
                     for K in 1 .. Plan.Slots loop
                        Number (46);
                        Show (Plan.Slot (K), B.Slot_Offset (F, I.Slot_Id (K)));
                     end loop;
                     for K in 1 .. Plan.Slots loop
                        declare
                           S : constant I.Slot_Id := I.Slot_Id (K);
                           Count : constant Natural :=
                             (if not B.Has_Slot_Home (F, S) then 0
                              elsif U.Is_Aggregate (Id, S)
                              then U.Slot_Field_Count (Id, S)
                              elsif U.Is_Array (Id, S) then Natural
                                (I.Element_Total'Min
                                   (2, U.Slot_Array_Length (Id, S)))
                              else 0);
                        begin
                           for Field in 1 .. Count loop
                              Number (50);
                              Number (K);
                              Number (Field);
                              Wide (B.Field_Offset
                                (U, Id, F, S, I.Part_Position (Field), Facts));
                              Put (ASCII.LF);
                           end loop;
                        end;
                     end loop;
                     for K in 1 .. Plan.Values loop
                        Number (47);
                        Show
                          (Plan.Value (K), B.Value_Offset (F, I.Value_Id (K)));
                     end loop;
                  end;
               end if;
            end loop;
         end Allocation;

         procedure Pipeline;
         procedure Pipeline is
            package R renames Landin.Build_Reports;
            package O renames Landin.Optimization;
            package L renames Landin.Targets.Levels;
            Allocating : constant Boolean := Header < 65_364;
            Placing : constant Boolean := Header <= 65_371;
            Profile : constant Natural :=
              (if not Placing then (65_409 - Header) / 4
               elsif (65_371 - Header) mod 4 = 3 then 5
               else (65_371 - Header) mod 4);
            Options : constant O.Options :=
              (Optimize => O.Objective'Val (Natural'Min (Profile, 2)),
               Specialize =>
                 (case Profile is
                     when 0 | 3 => O.Off,
                     when 4 => O.All_Eligible,
                     when others => O.Auto));
            Facts : constant Landin.Targets.Target_Facts := P.Target (Work);
            Level : constant L.Feature_Level :=
              (if not Allocating then L.Default_Level (Facts)
               elsif Header < 65_244 then
                 (case (65_243 - Header) / 4 mod 4 is
                     when 0 => L.Level_Named (Facts, "armv8-a"),
                     when 1 => L.Level_Named (Facts, "armv8.1-a"),
                     when 2 => L.Level_Named (Facts, "armv8-a+crypto"),
                     when others =>
                        L.Level_Named (Facts, "armv8-a+crypto+sha3"))
               else (case (65_363 - Header) / 4 mod 5 is
                       when 0 => L.Level_Named (Facts, "x86-64-v1"),
                       when 1 => L.Level_Named (Facts, "x86-64-v2"),
                       when 2 => L.Level_Named (Facts, "x86-64-v3"),
                       when 3 => L.Level_Named (Facts, "x86-64-v4"),
                       when others =>
                          L.Level_Named (Facts, "x86-64-v3-crypto")));
            Report : R.Report;
         begin
            if not Placing then
               Snapshot (26);
            end if;
            I.Pipeline.Run_Passes
              (U, Facts, Level, Options, Report, Keep_Locals => Profile = 5);
            I.Pipeline.Verify_Passes (U, Facts);
            if Placing then
               Snapshot (27);
               if Allocating then
                  --  arm_reference.py inserts the arm64 observer here.
                  if Header < 65_244 then
                     raise Program_Error with "build the arm64 observer";
                  end if;
                  Allocation (Options);
               else
                  Placement (Profile >= 2);
               end if;
               return;
            end if;
            for K in 1 .. Report.Specialization_Count loop
               declare
                  A : constant R.Specialization_Decision :=
                    Report.Nth_Specialization (K);
               begin
                  Number (15);
                  Number (Natural (A.Item));
                  Number (Natural (A.Template));
                  Number (Natural (U.Item_For_Instance (A.Instance_Position)));
                  Number (R.Specialization_Action'Pos (A.Action));
                  Number (R.Decision_Reason'Pos (A.Reason));
                  Number (A.Entry_Calls);
                  Number (A.Loop_Depth);
                  Wide (A.Represented_Bytes);
                  Number (A.Benefit);
                  Number (A.Estimated_Growth);
                  Number (A.Direct_Calls_Made);
                  Number (Boolean'Pos (A.Retains_Evidence_ABI));
                  Number (Boolean'Pos (A.Retains_Fallback));
                  Put (ASCII.LF);
               end;
            end loop;
            for K in 1 .. Report.Copy_Count loop
               declare
                  D : constant R.Copy_Decision := Report.Nth_Copy (K);
               begin
                  Number (10);
                  Number (Natural (D.Caller));
                  Number (Natural (D.Callee));
                  Number (R.Copy_Reason'Pos (D.Reason));
                  Number (D.Weight);
                  Number (D.Depth);
                  Number (Natural (D.Within));
                  Site (D.Site);
               end;
            end loop;
            Snapshot (27);
            Show_Homes;
            for J in 1 .. U.Item_Count loop
               declare
                  Id : constant I.Item_Id := I.Item_Id (J);
                  Spans : constant I.Liveness.Interval_Vectors.Vector :=
                    I.Liveness.Slot_Intervals
                      (U, Id, I.Control_Flow.Make (U, Id));
               begin
                  for K in 1 .. U.Slot_Count (Id) loop
                     if I.Liveness.Unused_Local
                       (U, Id, I.Slot_Id (K), Spans (K))
                     then
                        Number (36);
                        Number (J);
                        Number (K);
                        Put (ASCII.LF);
                     end if;
                  end loop;
               end;
            end loop;
         end Pipeline;
      begin
         Lower.Run (Work, Outcome);
         Number (if P.Failed (Work) then P.Report (Work).Count else 0);
         Put (ASCII.LF);
         if P.Failed (Work) then
            Show_Issues (P.Report (Work), False);
            return;
         end if;
         if Tag in 64_080 .. 64_081 then
            --  The first instruction of a branching routine has a real
            --  owner. Remove it, redirect it, then restore it.
            declare
               use type I.Verifier.Fault_Kind;
               use type I.Item_Id;
               Id : constant I.Item_Id := 1;
               Owner : constant I.Block_Id := U.Block_Of (Id, 1);
               procedure Observe;
               procedure Observe is
                  Fault : constant I.Verifier.Fault :=
                    I.Verifier.Check (U, P.Target (Work));
               begin
                  if Fault.Kind = I.Verifier.Nothing_Wrong then
                     Number (1);
                  elsif Fault.Kind = I.Verifier.Block_Membership_Disagrees
                    and then Fault.Item = Id
                  then
                     Number (0);
                  else
                     raise Program_Error;
                  end if;
               end Observe;
            begin
               Observe;
               I.Testing_Support.Overwrite_Value_Block (U, Id, 1, I.No_Block);
               Observe;
               I.Testing_Support.Overwrite_Value_Block (U, Id, 1, 2);
               Observe;
               I.Testing_Support.Overwrite_Value_Block (U, Id, 1, Owner);
               Observe;
               Put (ASCII.LF);
               return;
            end;
         end if;
         if Static_Data or Routines then
            declare
               use type I.Item_Kind;
               package L renames Landin.Targets.Levels;
               Facts : constant Landin.Targets.Target_Facts := P.Target (Work);
               Level : constant L.Feature_Level :=
                 (if not Routines then L.Default_Level (Facts)
                  elsif Arm_Routines then
                    (case (64_838 - Request) mod 4 is
                       when 0 => L.Level_Named (Facts, "armv8-a"),
                       when 1 => L.Level_Named (Facts, "armv8.1-a"),
                       when 2 => L.Level_Named (Facts, "armv8-a+crypto"),
                       when others =>
                          L.Level_Named (Facts, "armv8-a+crypto+sha3"))
                  else (case (64_853 - Request) mod 5 is
                          when 0 => L.Level_Named (Facts, "x86-64-v1"),
                          when 1 => L.Level_Named (Facts, "x86-64-v2"),
                          when 2 => L.Level_Named (Facts, "x86-64-v3"),
                          when 3 => L.Level_Named (Facts, "x86-64-v4"),
                          when others =>
                             L.Level_Named (Facts, "x86-64-v3-crypto")));
               Options : constant Landin.Optimization.Options :=
                 (Optimize => Landin.Optimization.Objective'Val (Goal),
                  Specialize => (if Goal = 0 then Landin.Optimization.Off
                                 else Landin.Optimization.Auto));
               Info : aliased Landin.Debugging.Information
                 (P.Trees (Work), P.Sources (Work));
               Report : Landin.Build_Reports.Report;
               Text : Ada.Strings.Unbounded.Unbounded_String;
               Main : I.Item_Id := I.No_Item;
            begin
               if Debug_Unit then
                  for Index in 1 .. P.Source_Count (Work) loop
                     Info.Append (P.Source (Work, P.Nth_Source (Work, Index)));
                  end loop;
               end if;
               I.Pipeline.Run_Passes
                 (U, Facts, Level, Options, Report, Keep_Locals => Debug_Unit);
               I.Pipeline.Verify_Passes (U, Facts);
               for J in 1 .. U.Item_Count loop
                  declare
                     Id : constant I.Item_Id := I.Item_Id (J);
                     D : constant I.Declaration_Id := U.Declares (Id);
                  begin
                     if U.Kind_Of (Id) = I.Routine and then Natural (D) /= 0
                       and then Data.Module_Path_Of (D) = ""
                       and then P.Identities (Work).Spelling (Data.Name_Of (D))
                         = "main" and then not U.Is_External (Id)
                     then
                        Main := Id;
                     end if;
                  end;
               end loop;
               if Header >= 65_383 then
                  Landin.Backend.X86_64.Emit
                    (U, Data, P.Identities (Work).all, Facts, Options,
                     Text, Report, Main, Level => Level,
                     Debug => (if Debug_Unit then Info'Access else null));
               else
                  Landin.Backend.Arm64.Emit
                    (U, Data, P.Identities (Work).all, Facts, Options,
                     Text, Report, Main, Level => Level,
                     Debug => (if Debug_Unit then Info'Access else null));
               end if;
               if Flags >= 4 then
                  for J in 1 .. Report.Routine_Count loop
                     declare
                        Stat : constant Landin.Build_Reports.Routine_Statistics
                          := Report.Nth_Routine (J);
                     begin
                        Number (52);
                        Number (Natural (Stat.Item));
                        Wide (Stat.Stack_Bytes);
                        Wide (Stat.Frame_Bytes);
                        Number (Stat.Spill_Count);
                        Wide (Stat.Spill_Bytes);
                        Wide (Stat.Save_Bytes);
                        Number (Natural (Stat.Shared_With));
                        Put (ASCII.LF);
                     end;
                  end loop;
               end if;
               --  Check the complete routine list independently of the
               --  spellings observed in the assembly and the object.
               for J in 1 .. U.Item_Count loop
                  declare
                     Id : constant I.Item_Id := I.Item_Id (J);
                  begin
                     if U.Kind_Of (Id) = I.Routine then
                        Number (J);
                        Number (Boolean'Pos (U.Is_External (Id)));
                        Number (Boolean'Pos (Landin.Backend.Is_Exported
                          (U, Data, Id, Main)));
                        Put (ASCII.LF);
                     end if;
                  end;
               end loop;
               Put (ASCII.LF);
               declare
                  Rendered : constant String :=
                    Ada.Strings.Unbounded.To_String (Text);
               begin
                  for Ch of Rendered loop
                     Put (Ch);
                  end loop;
               end;
               return;
            end;
         end if;
         if Header in 65_379 .. 65_385 then
            C_Plans;
            return;
         end if;
         if Header <= 65_409 then
            Pipeline;
            return;
         end if;
         if Header <= 65_416 then
            if Header = 65_410 then
               Inline_Calls (2);
            end if;
            Snapshot (26);
            I.Compare_Origins (U, Number'Access, Put'Access);
            I.In_Place.Run_On_Verified
              (U, P.Target (Work), Landin.Optimization.Objective'Val
                 (Natural'Min (2, (65_416 - Header) / 2)));
            Snapshot (27);
            Show_Homes;
            return;
         end if;
         if Header <= 65_436 then
            declare
               Facts : constant Landin.Targets.Target_Facts := P.Target (Work);
               Vectors : constant Boolean := Header < 65_427;
               Profile : constant Natural :=
                 (if not Vectors then (65_436 - Header) / 2
                  elsif Header = 65_419 then 0
                  elsif Header = 65_418 then 1
                  elsif Header = 65_417 then 4
                  else 2);
               package Levels renames Landin.Targets.Levels;
               Level : constant Levels.Feature_Level :=
                 (case Header is
                     when 65_426 => Levels.Level_Named (Facts, "x86-64-v1"),
                     when 65_425 => Levels.Level_Named (Facts, "x86-64-v2"),
                     when 65_423 => Levels.Level_Named (Facts, "x86-64-v4"),
                     when 65_422 =>
                        Levels.Level_Named (Facts, "x86-64-v3-crypto"),
                     when others => Levels.Default_Level (Facts));
               Objective : constant Landin.Optimization.Objective :=
                 Landin.Optimization.Objective'Val (Natural'Min (Profile, 2));
            begin
               if Profile = 4 then
                  Inline_Calls (2);
               end if;
               I.Verifier.Verify_Pass (U, P.Target (Work));
               I.Vector_Slots.Run_On_Verified (U, P.Target (Work), Objective);
               I.Verifier.Verify_Pass (U, P.Target (Work));
               I.Simplification.Run_On_Verified
                 (U, P.Target (Work), Objective, Profile = 3);
               I.Verifier.Verify_Pass (U, P.Target (Work));

               I.If_Conversion.Run_On_Verified (U, P.Target (Work), Objective);
               if not Vectors then
                  Snapshot (21);
               end if;
               I.Hoisting.Run_On_Verified (U, P.Target (Work), Objective);
               Snapshot (22);
               if Vectors then
                  I.Loop_Vectors.Run_On_Verified
                    (U, Facts, Level, Objective);
                  Snapshot (24);
                  I.Step_Vectors.Run_On_Verified
                    (U, Facts, Level, Objective);
                  Snapshot (25);
                  return;
               end if;
               I.Layout.Run_On_Verified (U, P.Target (Work), Objective);
               Snapshot (23);
               return;
            end;
         end if;
         if Header <= 65_470 then
            declare
               Profile : constant Natural := (65_470 - Header) / 2;
            begin
               if Profile = 6 then
                  Inline_Calls (2);
               end if;
               I.Compare_Bits
                 (U, P.Target (Work), Landin.Optimization.Objective'Val
                    (if Profile = 6 then 2 else Profile mod 3),
                  Profile >= 3);
               Origins;
            end;
         elsif Header <= 65_482 then
            Homes;
         elsif Header <= 65_488 then
            Inline_Calls ((65_488 - Header) / 2);
            Origins;
         elsif Header <= 65_506 then
            Specialize;
         elsif Header in 65_507 .. 65_512 then
            I.Verifier.Verify_Pass (U, P.Target (Work));
            I.Distinct_Scalars.Run_On_Verified
              (U, P.Target (Work),
               (if Header <= 65_508 then Landin.Optimization.Speed
                elsif Header <= 65_510 then Landin.Optimization.Size
                else Landin.Optimization.None));
            I.Verifier.Verify_Pass (U, P.Target (Work));
         elsif Header in 65_513 .. 65_516 then
            I.Layout.Run
              (U, P.Target (Work),
               (if Header <= 65_514 then Landin.Optimization.Speed
                else Landin.Optimization.Size));
            for J in 1 .. U.Item_Count loop
               declare
                  D : constant I.Declaration_Id :=
                    Landin.Backend.Symbol_Declaration (U, I.Item_Id (J));
               begin
                  Number (9);
                  if Natural (D) = 0 then
                     Number (0);
                  else
                     declare
                        Name : constant String :=
                          Landin.Backend.Qualified_Symbol
                            (Data, D, P.Identities (Work).Spelling
                               (Data.Name_Of (D)));
                     begin
                        Number (Name'Length);
                        for Ch of Name loop
                           Number (Character'Pos (Ch));
                        end loop;
                     end;
                  end if;
                  Put (ASCII.LF);
               end;
            end loop;
         elsif Header <= 65_518 then
            Analysis;
            return;
         end if;
         Projection;
      end Lowered_Code;

      procedure Wide (N : Landin.Targets.Byte_Count) is
      begin
         for Ch of Landin.Targets.Byte_Count'Image (N) loop
            Put (Ch);
         end loop;
      end Wide;

      procedure Shape (Field : C.Field_Shape);
      procedure Describe (Part : C.Signature_Part);
      procedure Describe (Part : C.Signature_Part) is
      begin
         Number (T.Type_Kind'Pos (Part.Kind));
         case Part.Kind is
            when T.Aggregate =>
               if Map.Holds (Part.Nominal) then
                  Number (Natural (Map.Template_Of (Part.Nominal)));
               else
                  --  A multiple-result aggregate has no nominal declaration.
                  Number (0);
               end if;
            when T.Fixed_Array =>
               Wide (Landin.Targets.Byte_Count (Part.Length));
               --  The checker stores plain scalar and nominal elements
               --  separately in signatures and reference descriptors.
               if Part.Element_Shape.Kind not in C.Scalar_Field
                 or else Map.Holds (Part.Element_Shape.Signature)
                 or else Map.Holds (Part.Element_Shape.Atoms)
               then
                  Shape (Part.Element_Shape);
               elsif Map.Has_Layout (Part.Nominal) then
                  Describe ((Kind => T.Aggregate, Nominal => Part.Nominal,
                             others => <>));
               else
                  Number (T.Type_Kind'Pos (Part.Element));
               end if;
            when T.Pointer_Value | T.Slice_Value =>
               declare
                  D : constant C.Reference_Descriptor :=
                    Map.Descriptor_Of (Part.Reference);
               begin
                  Number (T.Reference_View'Pos (D.View));
                  Number (Boolean'Pos (D.Mutable));
                  Number (Natural (D.Empty_Atom));
                  Describe
                    ((Kind => D.Referent,
                      Nominal => (if D.Referent in T.Fixed_Array
                                  then D.Element_Nominal else D.Nominal),
                      Element => D.Element,
                      Reference => D.Reference, Signature => D.Signature,
                      Length => D.Length, Element_Shape => D.Element_Shape,
                      Atoms => D.Atoms, others => <>));
               end;
            when T.Atom_Value =>
               Number (Map.Encoding_Width (Part.Atoms));
               Number (Map.Atom_Count (Part.Atoms));
               for I in 1 .. Map.Atom_Count (Part.Atoms) loop
                  Number (Natural (Map.Nth_Atom (Part.Atoms, I)));
                  if Map.Encoding_Width (Part.Atoms) > 0 then
                     Wide (Landin.Targets.Byte_Count
                             (Map.Nth_Encoding (Part.Atoms, I)));
                  end if;
               end loop;
            when T.Function_Value =>
               declare
                  Sig : constant C.Signature_Id := Part.Signature;
               begin
                  Number (Boolean'Pos (Map.Signature_Uses_C_ABI (Sig)));
                  Number (Boolean'Pos (Map.Signature_Is_Variadic (Sig)));
                  Number (Boolean'Pos (Map.Signature_Never_Returns (Sig)));
                  Number (Map.Signature_Parameter_Count (Sig));
                  for I in 1 .. Map.Signature_Parameter_Count (Sig) loop
                     declare
                        Param : constant C.Signature_Part :=
                          Map.Nth_Signature_Parameter (Sig, I);
                     begin
                        Number (X.Parameter_Convention'Pos
                                  (Param.Convention));
                        Number (Boolean'Pos (Param.Escaping));
                        Number (Param.Escaping_Into);
                        Describe (Param);
                     end;
                  end loop;
                  Number (Map.Signature_Result_Count (Sig));
                  for I in 1 .. Map.Signature_Result_Count (Sig) loop
                     Describe (Map.Nth_Signature_Result (Sig, I));
                     Number (Map.Signature_Return_Source_Count (Sig, I));
                     for J in 1 .. Map.Signature_Return_Source_Count
                       (Sig, I)
                     loop
                        Number
                          (Map.Nth_Signature_Return_Source (Sig, I, J));
                        Number (Boolean'Pos
                          (Map.Nth_Signature_Return_Source_Held
                             (Sig, I, J)));
                     end loop;
                  end loop;
                  Number (C.Error_Set_Form'Pos
                            (Map.Signature_Error_Form (Sig)));
                  if Map.Signature_Error_Form (Sig) in C.Concrete then
                     Describe
                       ((Kind => T.Atom_Value,
                         Atoms => Map.Signature_Errors (Sig), others => <>));
                  end if;
               end;
            when T.No_Value .. T.Bool => null;
            when others => raise Program_Error;
         end case;
      end Describe;

      procedure Shape (Field : C.Field_Shape) is
      begin
         case Field.Kind is
            when C.Scalar_Field =>
               if Map.Holds (Field.Signature) then
                  Describe ((Kind => T.Function_Value,
                             Signature => Field.Signature, others => <>));
               elsif Map.Holds (Field.Atoms) then
                  Describe ((Kind => T.Atom_Value,
                             Atoms => Field.Atoms, others => <>));
               else
                  Number (T.Type_Kind'Pos (Field.Element));
               end if;
            when C.Reference_Field =>
               Describe
                 ((Kind => Map.Descriptor_Of (Field.Reference).Kind,
                   Reference => Field.Reference, others => <>));
            when C.Aggregate_Field =>
               Describe ((Kind => T.Aggregate, Nominal => Field.Nominal,
                          others => <>));
            when C.Fixed_Array_Field =>
               Number (T.Type_Kind'Pos (T.Fixed_Array));
               Wide (Landin.Targets.Byte_Count (Field.Length));
               Shape (Map.Array_Field_Element (Field));
            when C.Variant_Field => raise Program_Error;
         end case;
      end Shape;

      --  Print semantic keys, never intern positions. Discovery order is
      --  private to each checker. Entry and hidden argument order matter.
      procedure Instances;
      procedure Instances is
         procedure Actual (Key : C.Actual_Key);
         procedure Actual (Key : C.Actual_Key) is
         begin
            if C.Actual_Kind_Of (Key) in C.Fixed_Actual_Kind then
               Number (0);
               Wide (Landin.Targets.Byte_Count (C.Fixed_Magnitude_Of (Key)));
               return;
            end if;
            case C.Type_Form_Of (Key) is
               when C.Scalar_Actual_Type =>
                  Number (T.Type_Kind'Pos (Map.Scalar_Of (Key)));
               when C.Nominal_Actual_Type =>
                  declare
                     Id : constant C.Nominal_Type_Id := Map.Nominal_Of (Key);
                  begin
                     Number (24);
                     Number (Natural (Map.Template_Of (Id)));
                     Number (Map.Instance_Actual_Count (Id));
                     for J in 1 .. Map.Instance_Actual_Count (Id) loop
                        Actual (Map.Nth_Instance_Actual (Id, J));
                     end loop;
                  end;
               when C.Any_Actual_Type =>
                  Number (26);
                  Number (Natural (Map.Concept_Declaration
                            (Map.Any_Concept_Of (Key))));
               when C.Fixed_Array_Actual_Type =>
                  Number (25);
                  Wide (Landin.Targets.Byte_Count (Map.Array_Length_Of (Key)));
                  Shape (Map.Array_Element_Shape_Of (Key));
               when C.Atom_Set_Actual_Type =>
                  Describe ((Kind => T.Atom_Value,
                             Atoms => Map.Atom_Set_Of (Key), others => <>));
               when C.Reference_Actual_Type =>
                  declare
                     Ref : constant C.Reference_Id := Map.Reference_Of (Key);
                  begin
                     Describe ((Kind => Map.Descriptor_Of (Ref).Kind,
                                Reference => Ref, others => <>));
                  end;
               when C.Function_Actual_Type =>
                  Describe ((Kind => T.Function_Value,
                             Signature => Map.Function_Signature_Of (Key),
                             others => <>));
            end case;
         end Actual;

         procedure Routine (Id : C.Routine_Instance_Id);
         procedure Routine (Id : C.Routine_Instance_Id) is
         begin
            if not Map.Holds (Id) then
               Number (0);
               return;
            end if;
            Number (Natural (Map.Routine_Template_Of (Id)));
            Number (Map.Routine_Actual_Count (Id));
            for J in 1 .. Map.Routine_Actual_Count (Id) loop
               Actual (Map.Nth_Routine_Actual (Id, J));
            end loop;
         end Routine;

         procedure Evidence (Id : C.Conformance_Id);
         procedure Evidence (Id : C.Conformance_Id) is
         begin
            Number (C.Conformance_Origin'Pos (Map.Conformance_Origin_Of (Id)));
            Number (Natural (Map.Concept_Declaration
                      (Map.Conformance_Concept (Id))));
            Actual (Map.Conformance_Target (Id));
            Number (Map.Conformance_Input_Count (Id));
            for J in 1 .. Map.Conformance_Input_Count (Id) loop
               Actual (Map.Nth_Conformance_Input (Id, J));
            end loop;
         end Evidence;

         procedure View (Id : C.Routine_Instance_Id);
         procedure View (Id : C.Routine_Instance_Id) is
            Previous : C.Routine_Instance_Id;
         begin
            if Map.Holds (Id) then
               Map.Activate_Routine_View (Id, Previous);
            end if;
            for I in 1 .. P.Source_Count (Work) loop
               declare
                  Tree : X.Tree renames X.Forest.Tree_Of
                    (P.Trees (Work).all, P.Nth_Source (Work, I)).all;
                  procedure Visit (N : X.Node_Id);
                  procedure Visit (N : X.Node_Id) is
                     Target : constant C.Routine_Instance_Id :=
                       Map.Routine_Target_Of (Tree, N);
                     Selected : constant C.Conformance_Id :=
                       Map.Evidence_Of (Tree, N);
                  begin
                     if Map.Holds (Target) then
                        Number (3);
                        Routine (Id);
                        Number (I);
                        Number (Natural (N));
                        Routine (Target);
                        Put (ASCII.LF);
                     end if;
                     if Map.Holds (Selected) or Map.Is_Erased_Forward (Tree, N)
                     then
                        Number (4);
                        Routine (Id);
                        Number (I);
                        Number (Natural (N));
                        Number (Map.Evidence_Entry_Of (Tree, N));
                        Number (Map.Evidence_Run_Position_Of (Tree, N));
                        Number (Boolean'Pos (Map.Is_Erased_Forward (Tree, N)));
                        if Map.Holds (Selected) then
                           Evidence (Selected);
                        end if;
                        Put (ASCII.LF);
                     end if;
                  end Visit;
               begin
                  if Map.Holds (Id) then
                     for N of Map.Overlaid_Nodes (Id, Tree) loop
                        Visit (N);
                     end loop;
                  else
                     for N in X.Node_Id'(1) .. X.Last_Node (Tree) loop
                        Visit (N);
                     end loop;
                  end if;
               end;
            end loop;
            if Map.Holds (Id) then
               Map.Restore_Routine_View (Previous);
            end if;
         end View;

         procedure Errors (Sig : C.Signature_Id);
         procedure Errors (Sig : C.Signature_Id) is
         begin
            Number (C.Error_Set_Form'Pos (Map.Signature_Error_Form (Sig)));
            if Map.Signature_Error_Form (Sig) in C.Concrete then
               declare
                  Set : constant C.Atom_Set_Id := Map.Signature_Errors (Sig);
               begin
                  Number (Map.Atom_Count (Set));
                  for J in 1 .. Map.Atom_Count (Set) loop
                     Number (Natural (Map.Nth_Atom (Set, J)));
                  end loop;
               end;
            end if;
            Put (ASCII.LF);
         end Errors;
      begin
         View (C.No_Routine_Instance);
         for I in 1 .. Map.Routine_Instance_Count loop
            declare
               Id : constant C.Routine_Instance_Id :=
                 C.Routine_Identities.Nth (Map, I);
            begin
               Number (1);
               Routine (Id);
               Number (Map.Routine_Evidence_Count (Id));
               for J in 1 .. Map.Routine_Evidence_Count (Id) loop
                  Number (Map.Nth_Routine_Evidence_Formal (Id, J));
                  Evidence (Map.Nth_Routine_Evidence (Id, J));
               end loop;
               Errors (Map.Routine_Signature_Of (Id));
               View (Id);
            end;
         end loop;
         for I in 1 .. Map.Conformance_Count loop
            declare
               Id : constant C.Conformance_Id :=
                 C.Conformance_Identities.Nth (Map, I);
            begin
               Number (2);
               Evidence (Id);
               Number (Map.Conformance_Entry_Count (Id));
               for J in 1 .. Map.Conformance_Entry_Count (Id) loop
                  Number (Natural (Map.Conformance_Provider_Declaration
                                    (Id, J)));
                  Routine (Map.Conformance_Provider_Instance (Id, J));
                  if Map.Is_Supplied_Through (Id, J) then
                     Number (Map.Conformance_Through_Field (Id, J));
                     Evidence (Map.Conformance_Through (Id, J));
                  end if;
               end loop;
               Put (ASCII.LF);
            end;
         end loop;
         for I in 1 .. Data.Declaration_Count loop
            declare
               Id : constant R.Declaration_Id := R.Declaration_Id (I);
            begin
               if Data.Sort_Of (Id) in R.Module_Function
                 and then Map.Holds (Map.Signature_Of (Id))
                 and then Map.Signature_Error_Form (Map.Signature_Of (Id))
                   not in C.Infallible
               then
                  Number (5);
                  Number (I);
                  Errors (Map.Signature_Of (Id));
               end if;
            end;
         end loop;
      end Instances;

      procedure Expressions;
      procedure Expressions is
         use type R.Verdict;
         use type T.Type_Kind;
      begin
         for I in 1 .. P.Source_Count (Work) loop
            declare
               Tree : X.Tree renames X.Forest.Tree_Of
                 (P.Trees (Work).all, P.Nth_Source (Work, I)).all;
            begin
               for N in X.Node_Id'(1) .. X.Last_Node (Tree) loop
                  if X.Kind (Tree, N) in X.Expression_Kind
                    and then Map.Type_Of (Tree, N) >= T.No_Value
                  then
                     Number (I);
                     Number (Natural (N));
                     Number (X.Node_Kind'Pos (X.Kind (Tree, N)));
                     Describe
                       ((Kind => Map.Type_Of (Tree, N),
                         Nominal => Map.Nominal_Of (Tree, N),
                         Length => Map.Array_Length (Tree, N),
                         Element => Map.Array_Element_Shape (Tree, N).Element,
                         Element_Shape => Map.Array_Element_Shape (Tree, N),
                         Signature => Map.Signature_Of (Tree, N),
                         Reference => Map.Reference_Of (Tree, N),
                         Atoms => Map.Atom_Set_Of (Tree, N), others => <>));
                     if X.Kind (Tree, N) in X.Call | X.Labeled_Application then
                        declare
                           Head : constant X.Node_Id := X.Callee_Of (Tree, N);
                        begin
                           Number (if Data.Verdict_Of (Tree, Head) = R.Bound
                                   then Natural (Data.Bound_To (Tree, Head))
                                   else 0);
                        end;
                     end if;
                     Put (ASCII.LF);
                  end if;
               end loop;
            end;
         end loop;
      end Expressions;
   begin
      if P.Failed (Work) then
         raise Program_Error with P.Rendered_Report (Work);
      end if;
      Checker.Run (Work, Outcome);
      if Header in 65_180 .. 65_520 and then not P.Failed (Work) then
         Lowered_Code;
         return;
      end if;
      --  The refusal header counts reports only for a rejected
      --  request. A warning on success must not hide the type table.
      Number (if P.Failed (Work) then P.Report (Work).Count else 0);
      Put (ASCII.LF);
      if P.Failed (Work) then
         Show_Issues (P.Report (Work), False);
         return;
      end if;
      if Header in 65_521 .. 65_522 then
         Instances;
         return;
      end if;
      if Bodies then
         declare
            Count : Natural := 0;
         begin
            for I in 1 .. Data.Declaration_Count loop
               if Data.Sort_Of (R.Declaration_Id (I)) in
                 R.Module_Binding | R.Local_Binding
               then
                  Count := Count + 1;
               end if;
            end loop;
            Number (Count);
            Put (ASCII.LF);
         end;
      end if;
      for I in 1 .. Data.Declaration_Count loop
         declare
            Id : constant R.Declaration_Id := R.Declaration_Id (I);
            Nom : constant C.Nominal_Type_Id := Map.Nominal_Of (Id);
         begin
            if (not Bodies and then Data.Sort_Of (Id) in
                  R.Module_Function | R.Module_Type
                  | R.Module_Binding | R.Module_Atom)
              or else (Bodies and then Data.Sort_Of (Id) in
                         R.Module_Binding | R.Local_Binding)
            then
               Number (I);
               Describe
                 ((Kind => Map.Type_Of (Id), Nominal => Nom,
                   Length => Map.Array_Length (Id),
                   Element => Map.Array_Element_Shape (Id).Element,
                   Element_Shape => Map.Array_Element_Shape (Id),
                   Signature => Map.Signature_Of (Id),
                   Reference => Map.Reference_Of (Id),
                   Atoms => Map.Atom_Set_Of (Id), others => <>));
               if Map.Has_Layout (Nom)
                 and then Natural (Map.Template_Of (Nom)) = I
               then
                  Number (Landin.Layouts.Policy'Pos (Map.Layout_Of (Nom)));
                  Wide (Map.Layout_Extent (Nom));
                  Number (Natural (Map.Layout_Alignment (Nom)));
                  Wide (Map.Layout_Size (Nom));
                  Number (Map.Layout_Field_Count (Nom));
                  for J in 1 .. Map.Layout_Field_Count (Nom) loop
                     declare
                        F : constant C.Field_Shape :=
                          Map.Field_Shape_Of (Nom, J);
                     begin
                        Wide (Map.Field_Offset (Nom, J));
                        Number (F.Packing.First);
                        Number (F.Packing.Bits);
                        Number (F.Packing.Storage);
                        if F.Kind in C.Variant_Field then
                           Number (28);
                           Number (T.Type_Kind'Pos (F.Element));
                           Number (F.Cases);
                           for K in 1 .. F.Cases loop
                              declare
                                 Count : constant Natural :=
                                   Map.Variant_Case_Field_Count (Nom, J, K);
                              begin
                                 Number (Count);
                                 for L in 1 .. Count loop
                                    Shape (Map.Nth_Variant_Case_Field
                                             (Nom, J, K, L));
                                 end loop;
                              end;
                           end loop;
                        else
                           Shape (F);
                        end if;
                     end;
                  end loop;
               end if;
               Put (ASCII.LF);
            end if;
         end;
      end loop;
      if Bodies then
         Expressions;
      else
         P.Show_Constants (Work, Put'Access);
      end if;
   end Show_Types;

   procedure Resolve
     (Facts : Landin.Targets.Target_Facts; Check : Boolean := False);
   procedure Resolve
     (Facts : Landin.Targets.Target_Facts; Check : Boolean := False) is
      package P renames Landin.Stages;
      package R renames Landin.Resolution;
      package D renames Landin.Diagnostics;
      package X renames Landin.Syntax;
      Work : P.Compilation := P.Create (Facts);
      Parser : P.Syntax.Instance;
      Config : P.Configuration.Instance;
      Resolver : P.Resolution.Instance;
      Outcome : P.Stage_Outcome;

   begin
      for I in 1 .. Sources.Count loop
         declare
            Item : constant S.Snapshot_Reference :=
              Sources.Get (Sources.Nth (I));
            Id : constant S.Source_Id :=
              P.Add_Source (Work, S.Name (Item), S.Text (Item));
         begin
            if Natural (Id) /= I then
               raise Program_Error;
            end if;
         end;
      end loop;
      Parser.Run (Work, Outcome);
      Config.Run (Work, Outcome);
      if P.Failed (Work) then
         raise Program_Error with P.Rendered_Report (Work);
      end if;
      Resolver.Run (Work, Outcome);
      if Check then
         Show_Types (Work);
         return;
      end if;
      declare
         Data : R.Table renames P.Meanings (Work).all;
         Issues : constant D.Diagnostic_List := P.Report (Work);
      begin
         Number (Data.Scope_Count);
         Number (Data.Declaration_Count);
         Number (Issues.Count);
         Put (ASCII.LF);
         Show_Table (Data, P.Identities (Work).all);
         for I in 1 .. Sources.Count loop
            declare
               Source : constant S.Source_Id := Sources.Nth (I);
               Tree : X.Tree renames
                 X.Forest.Tree_Of (P.Trees (Work).all, Source).all;
            begin
               for Node in X.Node_Id'(1) .. X.Last_Node (Tree) loop
                  Show_Meaning (Data, Tree, Node);
                  Put (ASCII.LF);
               end loop;
            end;
         end loop;
         Show_Issues (Issues, True);
      end;
   end Resolve;

   --  Use Leading independently of the parser's linear spacing pass.
   procedure Prelude (Item : S.Snapshot);
   procedure Prelude (Item : S.Snapshot) is
      package X renames Landin.Syntax;
      package D renames Landin.Diagnostics;
      Stream : T.Token_Stream;
      Report : D.Diagnostic_List;
      Indent : Natural := 0;
      Stop   : T.Token_Index := 1;
      use type S.Byte_Offset;
      use type T.Token_Index;
      use type T.Space_Kind;

      procedure Location (Part : S.Span);
      procedure Location (Part : S.Span) is
      begin
         Number (Natural (Part.First));
         Number (Natural (Part.Last));
      end Location;

      --  Restated notes distinguish the line search from fixes
      --  supplied directly by individual grammar productions.
      procedure Write_Trials (List : D.Diagnostic_List);
      procedure Write_Trials (List : D.Diagnostic_List) is
         function Written (Text : String) return Boolean
           is (Text'Length >= 11
               and then Text (Text'First .. Text'First + 10) = "written as ");
      begin
         for I in 1 .. List.Count loop
            declare
               Issue : constant D.Diagnostic := List.Get (I);
            begin
               if D.Message (D.Primary (Issue))
                 = "an import belongs before every declaration"
                 and then D.Fix_Count (Issue) > 0
               then
                  declare
                     Fix : constant D.Fix := D.Nth_Fix (Issue, 1);
                     Add : constant D.Edit := D.Nth_Edit (Fix, 1);
                     Drop : constant D.Edit := D.Nth_Edit (Fix, 2);
                  begin
                     Put ('M');
                     Number (I);
                     Number (Natural (D.Span_Of (Add).First));
                     Location (D.Span_Of (Drop));
                     Dump (D.Replacement (Add));
                     Put (ASCII.LF);
                  end;
               elsif D.Note_Count (Issue) > 0
                 and then Written (D.Nth_Note (Issue, 1))
               then
                  Put ('F');
                  Number (I);
                  Number (D.Fix_Count (Issue));
                  for J in 1 .. D.Fix_Count (Issue) loop
                     declare
                        Fix : constant D.Fix := D.Nth_Fix (Issue, J);
                        Edit : constant D.Edit := D.Nth_Edit (Fix, 1);
                     begin
                        if D.Edit_Count (Fix) /= 1 then
                           raise Program_Error;
                        end if;
                        Number (D.Applicability'Pos (D.Level (Fix)));
                        Location (D.Span_Of (Edit));
                        Dump (D.Replacement (Edit));
                     end;
                  end loop;
                  Put (ASCII.LF);
               end if;
            end;
         end loop;
      end Write_Trials;

      procedure Write_Reports (List : D.Diagnostic_List; Total : Natural);
      procedure Write_Reports (List : D.Diagnostic_List; Total : Natural) is
      begin
         Number (Total);
         Put (ASCII.LF);
         for I in 1 .. Total loop
            declare
               Issue : constant D.Diagnostic := List.Get (I);
               Code  : constant String := D.Code (Issue);
            begin
               Number (Natural'Value (Code (2 .. Code'Last)));
               Location (D.Span_Of (D.Primary (Issue)));
               Number (D.Label_Count (Issue));
               for J in 1 .. D.Label_Count (Issue) loop
                  Location (D.Span_Of (D.Nth_Label (Issue, J)));
               end loop;
               Put (ASCII.LF);
            end;
         end loop;
      end Write_Reports;
   begin
      T.Lexer.Lex (Item, Names, Stream);
      for I in 1 .. T.Count (Stream) loop
         declare
            Pieces : constant T.Space_Range := T.Leading (Stream, I);
            Starts : Boolean := I = 1;
         begin
            for J in Pieces.First .. Pieces.Last loop
               if T.Kind (T.Nth_Space (Stream, J)) = T.Line_End then
                  Starts := True;
               end if;
            end loop;
            if Starts then
               Indent := 0;
               if Pieces.Last >= Pieces.First
                 and then T.Kind (T.Nth_Space (Stream, Pieces.Last)) = T.Blanks
               then
                  Indent := Natural (S.Length
                    (T.Where (T.Nth_Space (Stream, Pieces.Last))));
               end if;
            end if;
            Number (Boolean'Pos (Starts));
            Number (Indent);
         end;
      end loop;
      Put (ASCII.LF);
      declare
         Parsed : constant X.Tree := X.Parser.Parse (Stream, Names, Report);
         Imports : constant Natural := X.Import_Count (Parsed);
         Reports : Natural := Report.Count;
         Nodes : Natural := Natural (X.Root (Parsed));
      begin
         --  The last prefix slot can be an error declaration. Its extent
         --  still ends at the last consumed token (or EOF for a hole).
         if Imports > 0 then
            declare
               Last : constant X.Node_Id :=
                 X.Slot (Parsed, X.Root (Parsed), Imports);
               Limit : constant S.Byte_Offset := X.Where (Parsed, Last).Last;
            begin
               if Prefix_Only then
                  --  Every fragment has one malformed import. Its one
                  --  report precedes any from the arbitrary suffix.
                  if Imports /= 1 or else Reports = 0
                    or else D.Code (Report.Get (1)) not in "L0100" | "L0103"
                  then
                     raise Program_Error;
                  end if;
                  Reports := 1;
                  Nodes := Natural (Last);
               end if;
               while Stop < T.Count (Stream)
                 and then T.Where (Stream, Stop).First < Limit
               loop
                  Stop := Stop + 1;
               end loop;
            end;
         end if;
         Number (Imports);
         Number (Natural (Stop));
         Number (T.Token_Kind'Pos (T.Kind (Stream, Stop)));
         Location (T.Where (Stream, Stop));
         Write_Reports (Report, Reports);
         if Header = 65_531 then
            declare
               Found : D.Diagnostic_List;
            begin
               D.Lexical.Report (Stream, Found);
               for I in 1 .. Reports loop
                  Found.Append (Report.Get (I));
               end loop;
               if Found.Has_Errors then
                  Found := X.Repairs.Restated (Item, Parsed, Found);
               end if;
               Put ('D');
               Write_Reports (Found, Found.Count);
               Write_Trials (Found);
               Dump (D.Text.Render (Found, Sources));
               Put (ASCII.LF);
               Dump (D.Text.Render (Found, Sources, 128));
               Put (ASCII.LF);
            end;
         end if;
         if Header in 65_531 .. 65_532 then
            --  These properties and filtered runs are absent from Dump.
            for Id in X.Node_Id'(1) .. X.Last_Node (Parsed) loop
               declare
                  K : constant X.Node_Kind := X.Kind (Parsed, Id);
                  use type X.Node_Kind;
               begin
                  if K in X.Function_Declaration | X.Type_Declaration
                    | X.Concept_Declaration | X.Conformance_Declaration
                    | X.Atom_Declaration | X.Binding
                  then
                     Number (Boolean'Pos (X.Is_Public (Parsed, Id)));
                  end if;
                  if K in X.Function_Declaration | X.Function_Type
                    | X.Concept_Entry
                  then
                     Number (Landin.Machine.Convention'Pos
                       (X.Machine_Convention (Parsed, Id)));
                     Number (Boolean'Pos (X.Uses_C_ABI (Parsed, Id)));
                     Number (Boolean'Pos (X.Is_Variadic (Parsed, Id)));
                     Number (Natural (X.Returns_Of (Parsed, Id)));
                     Number (Natural (X.Error_Set_Of (Parsed, Id)));
                     Number (X.Parameter_Count (Parsed, Id));
                     for J in 1 .. X.Parameter_Count (Parsed, Id) loop
                        Number (Natural (X.Nth_Parameter (Parsed, Id, J)));
                     end loop;
                  end if;
                  if K in X.Parameter | X.Named_Return | X.Field
                    | X.Binding
                  then
                     Number
                       (Boolean'Pos (X.Shares_Declared_Type (Parsed, Id)));
                     Number (Natural (X.Declared_Type (Parsed, Id)));
                  end if;
                  if K in X.Function_Declaration | X.Binding then
                     declare
                        A : constant X.Machine_Attributes :=
                          X.Attributes (Parsed, Id);
                     begin
                        Location (A.Section);
                        Location (A.Alignment);
                        Location (A.Vector);
                        Location (A.Region);
                        Number (Boolean'Pos (A.Keep));
                        Number (Boolean'Pos (A.Thread));
                        Number (Boolean'Pos (A.Boot_Stage));
                     end;
                     Location (X.Link_Symbol_Span (Parsed, Id));
                     if K = X.Function_Declaration then
                        Number (X.Generic_Formal_Count (Parsed, Id));
                        for J in 1 .. X.Generic_Formal_Count (Parsed, Id) loop
                           Number
                             (Natural (X.Nth_Generic_Formal (Parsed, Id, J)));
                        end loop;
                     end if;
                  end if;
                  if K in X.Call | X.Labeled_Application | X.Element_Index
                    | X.Multiply .. X.Logical_Or
                  then
                     Location (X.Continued_At (Parsed, Id));
                  end if;
                  case K is
                     when X.Assignment =>
                        Number (T.Assignment_Operator'Pos
                          (X.Assignment_Operation (Parsed, Id)));
                     when X.For_Statement =>
                        Number (Boolean'Pos
                          (X.Traversal_Is_Inclusive (Parsed, Id)));
                     when X.Match_Binding =>
                        Number (Boolean'Pos (X.Is_Mutable (Parsed, Id)));
                        Number (X.Parameter_Convention'Pos
                          (X.Convention_Of (Parsed, Id)));
                     when X.Binding =>
                        Number (Boolean'Pos (X.Is_Mutable (Parsed, Id)));
                        Number (Natural (X.Value_Of (Parsed, Id)));
                     when X.Call | X.Labeled_Application =>
                        if Natural (S.Length
                          (X.Else_Left_At (Parsed, Id))) > 0
                        then
                           Location (X.Else_Left_At (Parsed, Id));
                        end if;
                        Number (Natural (X.Recovery_Of (Parsed, Id)));
                        Number (X.Argument_Count (Parsed, Id));
                        for J in 1 .. X.Argument_Count (Parsed, Id) loop
                           Number (Natural (X.Nth_Argument (Parsed, Id, J)));
                        end loop;
                     when X.Recovery_Clause =>
                        Number (Boolean'Pos (X.Ignores_Failure (Parsed, Id)));
                        Number (Natural (X.Else_Body (Parsed, Id)));
                        if X.Binding_Keeps_Recovery (Parsed, Id) then
                           Number (1);
                        end if;
                     when X.Call_Argument =>
                        Number (Boolean'Pos (X.Is_Fill_Argument (Parsed, Id)));
                        Number
                          (Natural (X.Expression_Projection (Parsed, Id)));
                        Number (Natural (X.Type_Projection (Parsed, Id)));
                     when X.Assembly_Operand =>
                        Number (X.Operand_Direction'Pos
                          (X.Direction_Of (Parsed, Id)));
                     when X.Parameter =>
                        Number (X.Parameter_Convention'Pos
                          (X.Convention_Of (Parsed, Id)));
                        Number (Boolean'Pos (X.Is_Escaping (Parsed, Id)));
                        Number (Natural (X.Escaping_Target (Parsed, Id)));
                     when X.Return_Source =>
                        Number (Boolean'Pos (X.Is_Held (Parsed, Id)));
                     when X.Slice_Type | X.Pointer_Type =>
                        Number
                          (Boolean'Pos (X.Is_Referent_Mutable (Parsed, Id)));
                     when X.Type_Declaration | X.Struct_Body =>
                        Number (Landin.Layouts.Policy'Pos
                          (X.Layout_Of (Parsed, Id)));
                        if K = X.Struct_Body then
                           Number (X.Representation_Width (Parsed, Id));
                        end if;
                     when X.Atom_Union_Type =>
                        Number (Boolean'Pos (X.Has_Encodings (Parsed, Id)));
                        Number (X.Representation_Width (Parsed, Id));
                     when X.Integer_Literal =>
                        Number (T.Integer_Base'Pos (X.Base (Parsed, Id)));
                        Location (X.Digit_Span (Parsed, Id));
                     when others =>
                        null;
                  end case;
                  Put (ASCII.LF);
               end;
            end loop;
         end if;
         for Ch of X.Dump.Text (Parsed, Names) loop
            Put (Ch);
            if Ch = ASCII.LF then
               Nodes := Nodes - 1;
               exit when Nodes = 0;
            end if;
         end loop;
      end;
   end Prelude;

begin
   if Header = 65_530 then
      Catalogue;
      return;
   end if;
   for Index in 1 .. Count loop
      declare
         Name : constant String := Read;
         Id   : constant S.Source_Id :=
           Sources.Add (Name, Read (Header = 65_531));
      begin
         if Natural (Id) /= Index then
            raise Program_Error;
         end if;
      end;
   end loop;
   if Header in 65_180 .. 65_524 then
      Project ((if Tag = 64_305 then Landin.Targets.Linux_RV64
                elsif Tag = 64_304 then Landin.Targets.RV32
                elsif Target_Plans then Landin.Targets.Cortex_M
                elsif Header < 65_196 then Landin.Targets.Windows_Arm64
                elsif Header < 65_212 then Landin.Targets.Darwin_Arm64
                elsif Header < 65_228 then Landin.Targets.FreeBSD_Arm64
                elsif Header < 65_244 then Landin.Targets.Linux_Arm64
                elsif Header < 65_324 then Landin.Targets.Windows_X86_64
                elsif Header < 65_344 then Landin.Targets.FreeBSD_X86_64
                elsif Header < 65_364 then Landin.Targets.Linux_X86_64
                elsif Header < 65_368 then Landin.Targets.Linux_Arm64
                elsif Header <= 65_371 or Header = 65_385
                then Landin.Targets.Linux_X86_64
                elsif Header = 65_384 then Landin.Targets.FreeBSD_X86_64
                elsif Header = 65_383 then Landin.Targets.Windows_X86_64
                elsif Header = 65_382 then Landin.Targets.Linux_Arm64
                elsif Header = 65_381 then Landin.Targets.FreeBSD_Arm64
                elsif Header = 65_380 then Landin.Targets.Darwin_Arm64
                elsif Header = 65_379 then Landin.Targets.Windows_Arm64
                elsif Header = 65_421 then Landin.Targets.Linux_Arm64
                elsif Header = 65_420 then Landin.Targets.RV32
                elsif Header in 65_417 .. 65_426 or else Header mod 2 = 0
                then Landin.Targets.Linux_X86_64
                else Landin.Targets.RV32), True);
      return;
   elsif Header = 65_528 then
      Project (Landin.Targets.Linux_X86_64);
      return;
   elsif Header = 65_527 then
      Project (Landin.Targets.RV32);
      return;
   elsif Header in 65_525 .. 65_526 then
      Resolve ((if Header = 65_526 then Landin.Targets.Linux_X86_64
                else Landin.Targets.RV32), True);
      return;
   elsif Header = 65_529 then
      Resolve (Landin.Targets.Linux_X86_64);
      Resolve (Landin.Targets.RV32);
      return;
   elsif Header = 65_535 then
      Trees;
      return;
   elsif Header in 65_531 .. 65_534 then
      Number (Landin.Syntax.Parser.Nesting_Limit);
      Put (ASCII.LF);
      for Index in 1 .. Sources.Count loop
         Prelude (Sources.Get (Sources.Nth (Index)));
      end loop;
      return;
   end if;
   for Index in 1 .. Sources.Count loop
      Show (Sources.Get (Sources.Nth (Index)));
      Scan (Sources.Get (Sources.Nth (Index)));
   end loop;
end Reference;
