class AnkaCad1Workbench(Workbench):
    MenuText = "AnkaCad 1.0"
    ToolTip = "Projektovanje nameštaja"

    def Initialize(self):
        import ankacad.gui.assembly_command as sklop
        import ankacad.gui.cutlist_command as krojna
        import ankacad.gui.kant_command as _kant
        import ankacad.gui.korpus_command as korpus
        import ankacad.gui.materials_command as _materijali
        import ankacad.gui.panel_command as panel
        import ankacad.gui.project_command as projekat
        import ankacad.gui.reset_command as reset
        import ankacad.gui.settings_command as podesavanja
        import ankacad.gui.vrata_command as vrata
        import ankacad.gui.toolbar as traka

        self.appendToolbar(traka.TOOLBAR, [projekat.COMMAND])
        self.appendMenu(
            traka.MENU,
            [
                projekat.COMMAND,
                panel.COMMAND,
                korpus.COMMAND,
                vrata.COMMAND,
                sklop.COMMAND,
                krojna.COMMAND,
                podesavanja.COMMAND,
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
        import ankacad.gui.settings_dialog as podesavanja_dijalog

        izolacija.registruj()
        podesavanja_dijalog.skloni_dok()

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
