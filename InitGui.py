class AnkaCad1Workbench(Workbench):
    MenuText = "AnkaCad 1.0"
    ToolTip = "Projektovanje nameštaja"

    def Initialize(self):
        import ankacad.gui.assembly_command as sklop
        import ankacad.gui.cutlist_command as krojna
        import ankacad.gui.materials_command as materijali
        import ankacad.gui.panel_command as panel
        import ankacad.gui.project_command as projekat
        import ankacad.gui.reset_command as reset
        import ankacad.gui.toolbar as traka

        self.appendToolbar(traka.TOOLBAR, [projekat.COMMAND])
        self.appendMenu(
            traka.MENU,
            [projekat.COMMAND, panel.COMMAND, sklop.COMMAND, krojna.COMMAND, materijali.COMMAND, reset.COMMAND],
        )
        traka.prati_dokumente()
        traka.zakazi_natpis()
        import ankacad.gui.project_dock as projekat_panel

        projekat_panel.zakazi()

    def Activated(self):
        import ankacad.gui.project_dock as projekat_panel
        import ankacad.gui.toolbar as traka

        traka.zakazi_natpis()
        projekat_panel.zakazi()

    def ContextMenu(self, recipient):
        if recipient not in ("Tree", "View"):
            return
        import ankacad.gui.assembly_command as sklop

        if sklop.ima_izbor():
            self.appendContextMenu("", [sklop.COMMAND])

    def Deactivated(self):
        pass


Gui.addWorkbench(AnkaCad1Workbench())
