class AnkaCad1Workbench(Workbench):
    MenuText = "AnkaCad 1.0"
    ToolTip = "Projektovanje nameštaja"

    def Initialize(self):
        import ankacad.gui.assembly_command as sklop
        import ankacad.gui.cutlist_command as krojna
        import ankacad.gui.kant_command as kant
        import ankacad.gui.korpus_command as korpus
        import ankacad.gui.materials_command as materijali
        import ankacad.gui.panel_command as panel
        import ankacad.gui.project_command as projekat
        import ankacad.gui.reset_command as reset
        import ankacad.gui.toolbar as traka

        self.appendToolbar(traka.TOOLBAR, [projekat.COMMAND])
        self.appendMenu(
            traka.MENU,
            [
                projekat.COMMAND,
                panel.COMMAND,
                korpus.COMMAND,
                kant.COMMAND_KANT,
                sklop.COMMAND,
                krojna.COMMAND,
                materijali.COMMAND,
                reset.COMMAND,
            ],
        )
        traka.prati_dokumente()
        traka.zakazi_natpis()
        import ankacad.gui.body_command as _telo_element
        import ankacad.gui.isolate_command as izolacija
        import ankacad.gui.project_dock as projekat_panel

        _telo_element.COMMAND

        izolacija.registruj()
        projekat_panel.zakazi()

    def Activated(self):
        import ankacad.gui.project_dock as projekat_panel
        import ankacad.gui.toolbar as traka

        traka.zakazi_natpis()
        projekat_panel.zakazi()
        import ankacad.gui.isolate_command as izolacija

        izolacija.registruj()

    def ContextMenu(self, recipient):
        return

    def Deactivated(self):
        pass


Gui.addWorkbench(AnkaCad1Workbench())

try:
    import ankacad.gui.body_command as _telo_element
    import ankacad.gui.isolate_command as _izolacija

    _telo_element.COMMAND
    _izolacija.registruj()
except Exception:
    pass
