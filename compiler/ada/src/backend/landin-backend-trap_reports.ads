--  D361's report lines as D5020 writes them: each failed check calls one
--  reporter routine, and the record after the call names its line.
--
--  A hosted program with no selected panic handler writes one line to
--  standard error when a check fails, `FILE:LINE:COLUMN: trap: KIND`, or
--  `trap: KIND` for a site with no source (Landin.Panics owns the text).
--  A site no longer passes the line: its call to the reporter is followed
--  by a six-byte record, a 32-bit word and a 16-bit half-word, and the
--  reporter reads the record from its return address and writes the same
--  bytes.  The word is LINE * 4096 + COLUMN and the half-word FILE +
--  KIND * 8192, FILE an entry of the image's one table of strings, which
--  holds the kinds' endings, `: trap: KIND` and a newline, in its first
--  five entries and the files' names after them.  A column of zero says
--  the line is held whole, as an entry of the same table: its number is
--  the word's upper twenty bits and the half-word's sixteen above them.
--  A site is written whole when its line or column does not fit, its
--  file's name is longer than Name_Limit, or the table has no file entry
--  left, and always when it has no source; so every line has a record.
--
--  The reporter formats a line in Buffer_Bytes of stack, the last of them
--  the digits of a number as they are formed; a line held whole is
--  written from the table where it is.  This package keeps the table in
--  the order a backend meets each string, spells the record and the
--  table's strings, and decides nothing about sections or instructions.

private with Ada.Containers.Indefinite_Hashed_Maps;
private with Ada.Containers.Indefinite_Vectors;
private with Ada.Strings.Hash;
private with Ada.Strings.Unbounded;
with Landin.Panics;
with Landin.Provenance;

package Landin.Backend.Trap_Reports is

   Column_Limit : constant := 4096;
   Line_Limit : constant := 2 ** 20;
   File_Limit : constant := 8192;
   Kind_Entries : constant := 5;
   Name_Limit : constant := 72;
   Buffer_Bytes : constant := 128;

   type Table is tagged limited private;

   type Site is private;

   --  The record of a check at Origin failing as Reason, the strings it
   --  names added to the table.
   function Site_Of
     (Into : in out Table; Of_Plan : Landin.Panics.Plan;
      Origin : Landin.Provenance.Origin; Reason : Landin.Panics.Kind)
      return Site
     with Pre => Landin.Panics.Reports_Default (Of_Plan);

   --  The record's word and half-word as assembler expressions, the
   --  word's spelled LINE*4096+COLUMN so a reader of the assembly sees
   --  the site; and the line it reports without its newline, for a
   --  comment beside them.
   function Word (Of_Site : Site) return String;
   function Half (Of_Site : Site) return String;
   function Line (Of_Site : Site) return String;

   --  Text with every byte outside printable ASCII, and a semicolon, which
   --  some assemblers read as the end of a statement, as `?`, so that it
   --  can stand in an assembler comment.
   function Comment (Text : String) return String;

   --  Whether any site was recorded, so that the image needs the reporter
   --  and the table.
   function Used (Of_Table : Table) return Boolean;

   --  The table's entries, 0 .. Count - 1: the first Kind_Entries a kind's
   --  ending, or "" for a kind no site names, which the table leaves out
   --  and gives the offset zero.
   function Count (Of_Table : Table) return Natural;

   function Text (Of_Table : Table; Index : Natural) return String
     with Pre => Index < Count (Of_Table);

   --  The bytes as a double-quoted `.ascii`/`.asciz` operand: printable
   --  ASCII as itself, a quote and a backslash escaped, and every other
   --  byte, a path's included, as a three-digit octal escape.
   function Quoted (Bytes : String) return String;

private

   package Index_Maps is new Ada.Containers.Indefinite_Hashed_Maps
     (Key_Type => String, Element_Type => Natural,
      Hash => Ada.Strings.Hash, Equivalent_Keys => "=");

   package Text_Vectors is new Ada.Containers.Indefinite_Vectors
     (Index_Type => Natural, Element_Type => String);

   type Table is tagged limited record
      Seen : Index_Maps.Map;
      Strings : Text_Vectors.Vector :=
        Text_Vectors.To_Vector ("", Kind_Entries);
      Sites : Natural := 0;
   end record;

   type Site is record
      Word : Ada.Strings.Unbounded.Unbounded_String;
      Half : Ada.Strings.Unbounded.Unbounded_String;
      Line : Ada.Strings.Unbounded.Unbounded_String;
   end record;

end Landin.Backend.Trap_Reports;
