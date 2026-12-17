--  Fold a unit's verified scalar initializers once per emission.
generic
   Count : Natural;
   Facts : Landin.Targets.Target_Facts;
   Atoms_Ranked : Atom_Codes;
package Landin.Backend.Scalar_Images is
   function Folded
     (Of_Unit : IR.Unit; Item : IR.Item_Id) return Landin.Types.Folded;
end Landin.Backend.Scalar_Images;
