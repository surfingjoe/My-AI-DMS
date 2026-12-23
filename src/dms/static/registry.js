// Enhance only the human-readable, server-filtered registry. Never parse user text as HTML.
(() => {
    const fallback = document.querySelector("#fallback");
    if (!fallback || !window.Tabulator) return;

    const grid = document.querySelector("#grid");
    const pager = document.querySelector("#pager");
    const position = document.querySelector("#position");
    const source = fallback.querySelector("table");
    const headings = Array.from(source.tHead.rows[0].cells);
    const data = Array.from(source.tBodies[0].rows, row => {
        const link = row.querySelector("a");
        const values = {href: link.getAttribute("href"), secondary: row.querySelector("div").textContent};
        headings.forEach((heading, i) => {
            values[heading.dataset.field] = i ? row.cells[i].textContent : link.textContent;
        });
        return values;
    });

    function element(tag, text, className) {
        const node = document.createElement(tag);
        node.textContent = text;
        if (className) node.className = className;
        return node;
    }

    function documentCell(cell) {
        const row = cell.getData();
        const box = document.createElement("div");
        const link = element("a", row.name);
        link.href = row.href;
        box.append(link, element("div", row.secondary, "secondary"));
        return box;
    }

    function locationCell(cell) {
        // Prefer breaking after a slash or at a camel-case word boundary.
        const node = document.createElement("span");
        const parts = cell.getValue().split(/(?<=\/)|(?<=[a-z])(?=[A-Z])/);
        parts.forEach((part, i) => {
            if (i) node.append(document.createElement("wbr"));
            node.append(part);
        });
        return node;
    }

    function deletedCell(cell) {
        const value = cell.getValue();
        const time = element("time", value.slice(0, 10));
        time.title = value;
        if (value.length > 10) time.append(element("div", value.slice(11, 19), "secondary"));
        return time;
    }

    // The responsive module supplies the formatted DOM nodes for hidden columns.
    function collapsed(fields) {
        if (!fields.length) return null;
        const list = document.createElement("dl");
        for (const item of fields) {
            const value = document.createElement("dd");
            value.append(item.value);
            list.append(element("dt", item.title), value);
        }
        return list;
    }

    const options = {
        name: {minWidth: 255, widthGrow: 4, responsive: 0, formatter: documentCell},
        category: {minWidth: 145, widthGrow: 1.55, responsive: 1,
            formatter: cell => element("span", cell.getValue(), "classification")},
        location: {minWidth: 188, widthGrow: 2.3, responsive: 4, formatter: locationCell},
        associations: {minWidth: 159, widthGrow: 2, responsive: 5},
        revision: {width: 115, minWidth: 108, responsive: 3, hozAlign: "center", sorter: "number"},
        registered: {width: 139, minWidth: 133, responsive: 2},
        deleted: {width: 138, minWidth: 128, responsive: 2, formatter: deletedCell},
        state: {minWidth: 176, widthGrow: 2, responsive: 1},
    };
    const columns = headings.map(heading => {
        const field = heading.dataset.field;
        return {
            title: heading.textContent, field, sorter: "string",
            headerTooltip: "Sort by " + heading.textContent,
            formatter: cell => element("span", cell.getValue()),
            cssClass: "field-" + field, variableHeight: true, ...options[field],
        };
    });
    const trash = headings.some(heading => heading.dataset.field === "deleted");
    const table = new Tabulator(grid, {
        data, columns, layout: "fitColumns", resizableColumnFit: true,
        responsiveLayout: "collapse", responsiveLayoutCollapseFormatter: collapsed,
        pagination: true, paginationSize: 25, paginationSizeSelector: [10, 25, 50, 100],
        paginationElement: pager, paginationButtonCount: 5,
        initialSort: [{column: trash ? "deleted" : "name", dir: trash ? "desc" : "asc"}],
    });

    // All columns remain sortable even after some move below the document.
    const order = document.createElement("select");
    order.id = "registry-sort";
    order.setAttribute("aria-label", "Sort registry");
    for (const {field, title} of columns) {
        order.add(new Option(title + " · ascending", field + ":asc"));
        order.add(new Option(title + " · descending", field + ":desc"));
    }
    order.addEventListener("change", () => {
        const [field, direction] = order.value.split(":");
        table.setSort(field, direction);
    });
    table.on("dataSorted", sorters => {
        if (sorters.length) order.value = sorters[0].field + ":" + sorters[0].dir;
    });

    function updatePosition() {
        position.textContent = "Page " + table.getPage() + " of " + table.getPageMax();
    }
    table.on("pageLoaded", updatePosition);
    table.on("tableBuilt", () => {
        const controls = element("div", "", "compact-controls");
        const filters = document.querySelector(".filters");
        if (filters) {
            const toggle = element("button", Array.from(filters.elements).some(el => el.name && el.value) ? "Filters applied" : "Filters");
            filters.id = "filters";
            toggle.setAttribute("aria-controls", filters.id);
            toggle.setAttribute("aria-expanded", "false");
            toggle.addEventListener("click", () => {
                const expanded = filters.classList.toggle("expanded");
                toggle.setAttribute("aria-expanded", String(expanded));
            });
            controls.append(toggle);
        }
        controls.append(order);
        (filters || pager.parentElement).before(controls);
        grid.setAttribute("aria-label", trash ? "Trash registry" : "Document registry");
        for (const column of table.getColumns()) {
            const header = column.getElement();
            header.tabIndex = 0;
            header.setAttribute("aria-keyshortcuts", "Enter Space Shift+ArrowLeft Shift+ArrowRight");
            header.addEventListener("keydown", event => {
                if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    header.click();
                } else if (event.shiftKey && ["ArrowLeft", "ArrowRight"].includes(event.key)) {
                    event.preventDefault();
                    column.setWidth(column.getWidth() + (event.key === "ArrowLeft" ? -16 : 16));
                    table.getRows("visible").forEach(row => row.normalizeHeight());
                }
            });
        }
        const select = pager.querySelector("select");
        select.id = "rows-per-page";
        pager.querySelector("label").htmlFor = select.id;
        fallback.hidden = true;
        pager.hidden = false;
        updatePosition();
    });
})();
