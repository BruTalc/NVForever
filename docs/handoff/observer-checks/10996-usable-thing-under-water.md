# Does the crosshair take the water, or the usable thing lying under its surface?

Priority: P2
Needs: Honest Hearts, a save in Zion Canyon by the river; xNVSE for `GetCrosshairRef` in
the console; a person at the keyboard; screenshots of the prompt
Spec: #10996, [activators.md](../../spec-notes/activators.md) §9.1

Ours: something the player can use (an activator, an item, a container, a body) under the
crosshair and within activation reach keeps the prompt although the water's surface is
nearer; the water offers Drink only where nothing usable is under the crosshair
[hypothesis]. Until #10996 the water always won, and no bear trap in Zion's river could be
disarmed from above.

In the original, with the eye above the surface each time:

1. The bear trap 0x0100FB00 in Zion's river (HonestHearts.esm as load-order index 01;
   others: 0x0100FAFF, 0x0100FB01, 0x0100FB13). Stand in the water beside it, look down
   straight at it.
   - Which prompt is shown: the trap's, the water's, or none (screenshot)?
   - What does `GetCrosshairRef` print?
   - Press Activate once: is the trap disarmed, or does the player drink?
2. Move the crosshair slowly off the trap onto the bare river bed beside it, the player
   not moving. Does the prompt change to the water's, and at the trap's edge or away from
   it?
3. The same two looks at an item dropped in the shallows (drop any bottle there), once at
   about knee depth and once at about chest depth. Does the depth of water over the item
   change which one is taken?
4. Step back with the crosshair held on the trap until its prompt goes. How far is that
   (`GetDistance` from the player to the trap), and does the water's prompt take over
   there? Do the same with a trap on dry land: is the distance the same?
5. A body and a container under shallow water (kill something at the river's edge; any crate
   or ice chest there): the same look from above. Which prompt, and what does Activate do?
6. A large usable activator standing in water, such as Megaton's bomb with TTW: aim at the
   water beside its visible shape, near enough that the view still passes close by it. Does
   the water offer Drink there, or does the activator keep the prompt?

If the water wins in 1, the rule goes back to what it was, and the traps are disarmed some
other way (say which, if one is found: from under the surface, crouched).
